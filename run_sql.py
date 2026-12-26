import sqlite3
import sys

if len(sys.argv) != 2:
    sys.exit('Usage: python run_sql.py "SELECT ..."')

# mode=ro opens the database read-only, so queries here cannot change data
con = sqlite3.connect("file:leads.db?mode=ro", uri=True)
cur = con.execute(sys.argv[1])

if cur.description is None:
    print("No rows returned.")
else:
    print(" | ".join(col[0] for col in cur.description))
    for row in cur.fetchall():
        print(" | ".join(str(value) for value in row))
con.close()