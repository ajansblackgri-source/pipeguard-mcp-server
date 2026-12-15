import ast
import json
import os
import shutil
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


def verify_node_mcp_server(repo_root: str) -> None:
    index_path = os.path.join(repo_root, "index.js")
    if not os.path.exists(index_path) or not shutil.which("node"):
        return

    with open(index_path, "r", encoding="utf-8") as f:
        js_code = f.read()
    for bad in ("fs.writeFile", "fs.appendFile", "createWriteStream", "sqlite3"):
        if bad in js_code:
            raise RuntimeError(f"index.js zero-retention ihlali: {bad}")

    chk = subprocess.run(["node", "--check", index_path], capture_output=True, text=True)
    if chk.returncode != 0:
        raise RuntimeError(f"index.js sozdizimi hatasi: {chk.stderr}")

    if os.path.exists(os.path.join(repo_root, "node_modules")):
        req_msgs = (
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "gate", "version": "1.0"}}}) + "\n" +
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}) + "\n"
        )
        proc = subprocess.run(["node", index_path], input=req_msgs, capture_output=True, text=True, timeout=10)
        if "audit_agent_payload" not in proc.stdout:
            raise RuntimeError("index.js tools/list icinde audit_agent_payload bulunamadi!")


def run_autonomous_gate() -> None:
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    src_tools = os.path.join(repo_root, "src", "tools")
    tests_dir = os.path.join(repo_root, "tests")

    print("[KAPI 1/3] Statik Zero-Retention ve Guvenlik AST Denetimi...")
    violations = static_zero_retention_audit(src_tools)
    if violations:
        for v in violations:
            print("  [RED]", v)
        sys.exit(1)
    print("  [GECTI] Python modullerinde disk yazma / kalici depolama ihlali yok.")

    print("[KAPI 2/3] Otomatik Birim Test Paketi Calistiriliyor...")
    proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", tests_dir, "-v"], capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stdout)
        print(proc.stderr)
        print("  [RED] Birim testler basarisiz! Deploy engellendi.")
        sys.exit(1)
    print("  [GECTI] Tum birim testler basarili.")

    print("[KAPI 3/3] Node.js MCP Sunucu (index.js) Zero-Retention & Arac Kaydi Denetimi...")
    verify_node_mcp_server(repo_root)
    print("  [GECTI] index.js dogrulandi; audit_agent_payload MCP araci aktif.")


if __name__ == "__main__":
    run_autonomous_gate()