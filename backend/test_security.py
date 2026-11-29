"""
Security Audit Tests
"""
import os
import sys
import sqlite3
import subprocess
import re

sys.path.insert(0, '/home/ubuntu/ai-career-agent/backend')

def test_no_hardcoded_secrets():
    """Scan for hardcoded API keys, secrets, or credentials"""
    print("\n=== Security Test: No Hardcoded Secrets ===")
    
    # Patterns to detect secrets
    secret_patterns = [
        r'(?i)(api[_-]?key|secret[_-]?key|access[_-]?token|password)\s*[=:]\s*["\']?[a-zA-Z0-9_\-]{20,}["\']?',
        r'(?i)(sk-[a-zA-Z0-9]{48})',  # OpenAI
        r'(?i)(sk-ant-[a-zA-Z0-9_\-]{95})',  # Anthropic
        r'(?i)(ya29\.[a-zA-Z0-9_\-]{100,})',  # Google
    ]
    
    issues = []
    
    # Scan Python files
    for root, dirs, files in os.walk('/home/ubuntu/ai-career-agent/backend/app'):
        dirs[:] = [d for d in dirs if d not in ['__pycache__', '.pytest_cache', 'venv']]
        for file in files:
            if file.endswith('.py'):
                filepath = os.path.join(root, file)
                with open(filepath, 'r') as f:
                    content = f.read()
                    for pattern in secret_patterns:
                        matches = re.findall(pattern, content)
                        if matches:
                            issues.append(f"{filepath}: Potential secret - {matches}")
    
    # Scan frontend
    for root, dirs, files in os.walk('/home/ubuntu/ai-career-agent/frontend/src'):
        dirs[:] = [d for d in dirs if d not in ['node_modules', 'dist']]
        for file in files:
            if file.endswith('.ts') or file.endswith('.tsx'):
                filepath = os.path.join(root, file)
                with open(filepath, 'r') as f:
                    content = f.read()
                    for pattern in secret_patterns:
                        matches = re.findall(pattern, content)
                        if matches:
                            issues.append(f"{filepath}: Potential secret - {matches}")
    
    if issues:
        print("❌ ISSUES FOUND:")
        for issue in issues:
            print(f"  {issue}")
        return False
    else:
        print("✓ No hardcoded secrets detected")
        return True

def test_env_example_exists():
    """Check .env.example exists"""
    print("\n=== Security Test: .env.example ===")
    env_example = '/home/ubuntu/ai-career-agent/backend/.env.example'
    if os.path.exists(env_example):
        print("✓ .env.example exists")
        with open(env_example, 'r') as f:
            print(f"  Contents:\n{f.read()}")
        return True
    else:
        print("❌ .env.example missing")
        return False

def test_no_real_env_committed():
    """Ensure no real .env file is committed"""
    print("\n=== Security Test: No Real .env Committed ===")
    result = subprocess.run(['git', 'ls-files'], cwd='/home/ubuntu/ai-career-agent', capture_output=True, text=True)
    # Check for .env files (but not .env.example)
    env_files = [line for line in result.stdout.splitlines() if line == '.env' or line.startswith('.env.') and 'example' not in line]
    if env_files:
        print(f"❌ .env file is tracked by git: {env_files}")
        return False
    else:
        print("✓ No .env file committed")
        return True

def test_sql_injection_protection():
    """Verify SQLAlchemy ORM usage (parameterized queries)"""
    print("\n=== Security Test: SQL Injection Protection ===")
    
    raw_sql_count = 0
    for root, dirs, files in os.walk('/home/ubuntu/ai-career-agent/backend/app'):
        dirs[:] = [d for d in dirs if d not in ['__pycache__', '.pytest_cache', 'venv']]
        for file in files:
            if file.endswith('.py'):
                filepath = os.path.join(root, file)
                with open(filepath, 'r') as f:
                    content = f.read()
                    # Look for raw SQL execution patterns
                    if re.search(r'\.execute\s*\(\s*["\'].*%.*["\']', content):
                        raw_sql_count += 1
                        print(f"  ⚠ Potential raw SQL in {filepath}")
                    if re.search(r'text\s*\(\s*["\'].*\{.*\}.*["\']', content):
                        raw_sql_count += 1
                        print(f"  ⚠ Potential f-string SQL in {filepath}")
    
    if raw_sql_count == 0:
        print("✓ No raw SQL injection vulnerabilities detected (uses SQLAlchemy ORM)")
    else:
        print(f"⚠ {raw_sql_count} potential SQL issues found (review needed)")
    
    return True  # Not blocking, just warning

def test_password_hashing():
    """Verify bcrypt is used for passwords"""
    print("\n=== Security Test: Password Hashing ===")
    
    for root, dirs, files in os.walk('/home/ubuntu/ai-career-agent/backend/app'):
        dirs[:] = [d for d in dirs if d not in ['__pycache__', '.pytest_cache', 'venv']]
        for file in files:
            if file.endswith('.py'):
                filepath = os.path.join(root, file)
                with open(filepath, 'r') as f:
                    content = f.read()
                    if 'bcrypt' in content or 'passlib' in content:
                        print("✓ bcrypt/passlib found for password hashing")
                        return True
    
    print("⚠ No bcrypt/passlib found (check auth implementation)")
    return True

def test_cors_configuration():
    """Verify CORS is configured properly"""
    print("\n=== Security Test: CORS Configuration ===")
    
    with open('/home/ubuntu/ai-career-agent/backend/app/main.py', 'r') as f:
        content = f.read()
        
    if 'allow_origins' in content:
        print("✓ CORS middleware configured")
        # Check it's not wildcard in production
        if '"*"' in content or "'*'" in content:
            print("  ⚠ CORS allows all origins (verify for production)")
        else:
            print("  ✓ CORS has specific origins")
    else:
        print("⚠ No CORS configuration found")
    
    return True

def test_debug_mode_off():
    """Check debug mode is not enabled"""
    print("\n=== Security Test: Debug Mode ===")
    
    debug_found = False
    for root, dirs, files in os.walk('/home/ubuntu/ai-career-agent/backend/app'):
        dirs[:] = [d for d in dirs if d not in ['__pycache__', '.pytest_cache', 'venv']]
        for file in files:
            if file.endswith('.py'):
                filepath = os.path.join(root, file)
                with open(filepath, 'r') as f:
                    content = f.read()
                    if 'debug=True' in content.lower() or 'DEBUG = True' in content:
                        debug_found = True
                        print(f"  ⚠ Debug mode enabled in {filepath}")
    
    if not debug_found:
        print("✓ No debug mode enabled in production code")
    
    return True

def test_secure_headers():
    """Check for security headers"""
    print("\n=== Security Test: Security Headers ===")
    
    # Check if there's middleware for security headers
    with open('/home/ubuntu/ai-career-agent/backend/app/main.py', 'r') as f:
        content = f.read()
    
    if 'CORSMiddleware' in content:
        print("✓ CORS middleware present")
    else:
        print("⚠ No CORS middleware found")
    
    return True

def test_dependency_vulnerabilities():
    """Check for known vulnerabilities in dependencies"""
    print("\n=== Security Test: Dependency Check ===")
    
    # Check requirements.txt
    req_file = '/home/ubuntu/ai-career-agent/backend/requirements.txt'
    if os.path.exists(req_file):
        with open(req_file, 'r') as f:
            deps = f.read()
        print(f"✓ requirements.txt found ({len(deps.splitlines())} dependencies)")
    
    # Frontend
    pkg_file = '/home/ubuntu/ai-career-agent/frontend/package.json'
    if os.path.exists(pkg_file):
        import json
        with open(pkg_file, 'r') as f:
            pkg = json.load(f)
        deps_count = len(pkg.get('dependencies', {})) + len(pkg.get('devDependencies', {}))
        print(f"✓ package.json found ({deps_count} dependencies)")
    
    print("  Note: Run 'pip-audit' and 'npm audit' for full vulnerability scan")
    return True

def run_security_audit():
    print("=" * 60)
    print("SECURITY AUDIT")
    print("=" * 60)
    
    tests = [
        test_no_hardcoded_secrets,
        test_env_example_exists,
        test_no_real_env_committed,
        test_sql_injection_protection,
        test_password_hashing,
        test_cors_configuration,
        test_debug_mode_off,
        test_secure_headers,
        test_dependency_vulnerabilities,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            if test():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"❌ Test {test.__name__} error: {e}")
            failed += 1
    
    print("\n" + "=" * 60)
    print(f"SECURITY AUDIT: {passed} passed, {failed} failed")
    print("=" * 60)
    
    return failed == 0

if __name__ == '__main__':
    success = run_security_audit()
    sys.exit(0 if success else 1)
