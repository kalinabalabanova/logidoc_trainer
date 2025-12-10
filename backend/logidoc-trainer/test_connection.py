#!/usr/bin/env python3
"""
Test script to verify database connection with the exact same parameters as Navicat should use
"""

import psycopg2
import sys

def test_connection():
    try:
        # Connection parameters
        conn_params = {
            'host': 'localhost',
            'port': 5432,
            'database': 'GenericConcept',
            'user': 'app',
            'password': '3zzzzzz'
        }
        
        print("Testing connection with parameters:")
        for key, value in conn_params.items():
            if key == 'password':
                print(f"  {key}: {'*' * len(str(value))}")
            else:
                print(f"  {key}: {value}")
        
        # Connect to database
        conn = psycopg2.connect(**conn_params)
        cursor = conn.cursor()
        
        print("\n✅ Connection successful!")
        
        # Test access to all tables
        tables = ['app', 'document_type', 'canonical_field', 'custom_field', 
                 'field_synonym', 'document_template', 'app_document_template', 'document']
        
        print("\nTesting table access:")
        for table in tables:
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                count = cursor.fetchone()[0]
                print(f"  ✅ {table}: {count} records")
            except Exception as e:
                print(f"  ❌ {table}: ERROR - {e}")
        
        # Test a sample query from the app table
        print("\nTesting sample data from app table:")
        cursor.execute("SELECT app_name, description FROM app LIMIT 1")
        result = cursor.fetchone()
        if result:
            print(f"  App Name: {result[0]}")
            print(f"  Description: {result[1]}")
        
        cursor.close()
        conn.close()
        print("\n✅ All tests passed! Connection parameters are correct for Navicat.")
        
    except Exception as e:
        print(f"\n❌ Connection failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    test_connection()
