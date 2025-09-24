"""
New RAG System entry point using the refactored architecture.
This maintains compatibility with the original interface while using the new modular structure.
"""

# Import the refactored system
from src.rag_system import RAGSystem as RefactoredRAGSystem, recover_rag_system

# Create an alias for backward compatibility
RAGSystem = RefactoredRAGSystem

# Export the recovery function
__all__ = ['RAGSystem', 'recover_rag_system']

# If this file is run directly, perform recovery
if __name__ == "__main__":
    print("=== RAG SYSTEM REFACTORING COMPLETE ===")
    print("Testing refactored system...")
    
    try:
        rag = recover_rag_system()
        status = rag.get_system_status()
        
        print("✅ System initialized successfully!")
        print(f"📁 Categories: {len(status.categories)}")
        print(f"📄 Documents: {status.total_documents}")
        print(f"🔍 Vector stores loaded: {len(status.vector_stores_loaded)}")
        
        if status.categories:
            print(f"📂 Available categories: {', '.join(status.categories)}")
        
        integrity = rag.validate_system_integrity()
        if integrity["is_healthy"]:
            print("✅ System integrity: HEALTHY")
        else:
            print("⚠️  System integrity: ISSUES FOUND")
            for issue in integrity["issues"]:
                print(f"   - {issue}")
        
        print("\n=== REFACTORING COMPLETE ===")
        print("The new modular structure is ready!")
        print("- src/models/: Data models and entities")
        print("- src/services/: Business logic services")  
        print("- src/utils/: utilities and helpers")
        print("- src/config/: Configuration management")
        
    except Exception as e:
        print(f"❌ Error during system test: {e}")
        print("Please check the logs for details.")