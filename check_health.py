import sys
from src.utils.health import HealthChecker

def main():
    print("running Diagnostics...")
    print("-" * 40)
    
    report = HealthChecker.run_diagnostics()
    
    for component, result in report.items():
        if component == "overall_system_status": continue
        
        status = result["status"].upper()
        icon = "✅" if status == "OK" else "⚠️" if status == "WARNING" else "❌"
        
        print(f"{icon} [{component.upper()}]: {status}")
        print(f"      {result['message']}")
    
    print("-" * 40)
    overall = report["overall_system_status"].upper()
    print(f"OVERALL STATUS: {overall}")
    
    if overall == "ERROR":
        sys.exit(1)
    sys.exit(0)

if __name__ == "__main__":
    main()
