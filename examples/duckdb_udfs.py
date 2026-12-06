from invcheck.df import register_duckdb_udfs

import duckdb

con = register_duckdb_udfs(duckdb.connect())
print(con.execute("select invcheck_iban('DE89370400440532013000')").fetchall())
