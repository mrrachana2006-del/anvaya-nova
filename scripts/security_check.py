"""
Security audit script: Scans project source files for hardcoded API keys, tokens, or credentials.
"""
import os
import re

def run_security_check():
    suspicious_patterns = [
        re.compile(r"api[_-]?key\s*[:=]\s*['\"][a-zA-Z0-9_\-]{16,}['\"]", re.IGNORECASE),
        re.compile(r"bearer\s+[a-zA-Z0-9_\-\.]{20,}", re.IGNORECASE),
        re.compile(r"client_secret\s*[:=]\s*['\"][^'\"]+['\"]", re.IGNORECASE),
        re.compile(r"password\s*[:=]\s*['\"][^'\"]+['\"]", re.IGNORECASE)
    ]

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    found = []

    for root, dirs, files in os.walk(base_dir):
        if "node_modules" in dirs:
            dirs.remove("node_modules")
        if ".git" in dirs:
            dirs.remove(".git")
        if "dist" in dirs:
            dirs.remove("dist")

        for f in files:
            if f.endswith((".json", ".ts", ".tsx", ".py", ".md", ".csv", ".html")):
                path = os.path.join(root, f)
                with open(path, "r", encoding="utf-8", errors="ignore") as handle:
                    text = handle.read()
                    for pat in suspicious_patterns:
                        matches = pat.findall(text)
                        if matches:
                            found.append((os.path.relpath(path, base_dir), matches))

    if not found:
        print("SECURITY AUDIT PASSED: Zero API keys, secrets, or credentials found in project files.")
        return 0
    else:
        print("SECURITY AUDIT FAILED: Potential credentials discovered:")
        for p, m in found:
            print(f"  - {p}: {m}")
        return 1

if __name__ == "__main__":
    exit(run_security_check())

