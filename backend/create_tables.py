# backend/create_tables.py
from database import create_tables

print("🚀 Creating tables in 'codehistory' database...")
print("=" * 50)

tables = create_tables()

print("\n✅ Table creation completed!")
print("📋 Created tables:")
for table in tables:
    print(f"   ✓ {table}")

print("=" * 50)
