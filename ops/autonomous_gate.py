import ast
import os
import subprocess
import sys

FORBIDDEN_CALLS = {"eval", "exec", "compile", "open"}
FORBIDDEN_MODULES = {"sqlite3", "pickle", "shelve"}


def static_zero_retention_audit(src_dir: str) -> list[str]:
    violations = []
    for root, _, files in os.walk(src_dir):
        for fname in files:
            if not fname.endswith(".py"):
                continue
            fpath = os.path.join(root, fname)
            with open(fpath, "r", encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=fpath)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.split(".")[0] in FORBIDDEN_MODULES:
                            violations.append(f"{fname}: Yasakli kalici depolama modulu ({alias.name})")
                elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    if node.func.id in FORBIDDEN_CALLS:
                        violations.append(f"{fname}: Zero-retention ihlali olabilecek cagri ({node.func.id})")
    return violations


def run_autonomous_gate() -> None:
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    src_tools = os.path.join(repo_root, "src", "tools")
    tests_dir = os.path.join(repo_root, "tests")

    print("[KAPI 1/2] Statik Zero-Retention ve Guvenlik AST Denetimi...")
    violations = static_zero_retention_audit(src_tools)
    if violations:
        for v in violations:
            print("  [RED]", v)
        sys.exit(1)
    print("  [GECTI] Hicbir disk yazma / kalici depolama ihlali bulunamadi.")

    print("[KAPI 2/2] Otomatik Birim Test Paketi Calistiriliyor...")
    proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", tests_dir, "-v"], capture_output=True, text=True)
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr)
        print("  [RED] Birim testler basarisiz! Deploy engellendi.")
        sys.exit(1)
    print("  [GECTI] Tum birim testler basarili! Modul otonom yayina hazir.")


if __name__ == "__main__":
    run_autonomous_gate()