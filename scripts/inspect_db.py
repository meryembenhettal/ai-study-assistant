import pymysql

conn = pymysql.connect(host='localhost', user='root', password='', database='ai_study_assistant', charset='utf8mb4')
cur = conn.cursor()

cur.execute("SHOW TABLES")
tables = [row[0] for row in cur.fetchall()]

for table in tables:
    cur.execute(f"SHOW COLUMNS FROM `{table}`")
    cols = cur.fetchall()
    print(f"\n=== TABLE: {table} ===")
    for col in cols:
        print(f"  {col[0]:30s}  {col[1]}")

cur.close()
conn.close()
