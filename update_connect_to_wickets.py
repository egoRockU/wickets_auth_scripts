'''
This script is used to transfer users that is does not exist from wickets database (postgre)
It will make a copy of the data that does not inserted in the wickets_users yet.
'''

import pymysql
import psycopg2
from datetime import datetime

conn = pymysql.connect(
    host="host",
    database="database", 
    user="user",
    password="password",
    port='port'
)

postgre_conn = psycopg2.connect(
    host="host",
    database="database",
    user="user",
    password="password",
    port="port"
)

def convert(obj):
    if isinstance(obj, datetime):
        return obj.isoformat()
    return obj

# Table name (must exist in both databases with the same schema)
table_name = "api_customuser"
postgre_table_name = "connect_users"

def get_id_name_map(table, id_field, name_field):
    """Returns a dict mapping id to name from a lookup table."""
    with conn.cursor() as cur:
        cur.execute(f"SELECT {id_field}, {name_field} FROM {table}")
        return {str(row[0]): row[1] for row in cur.fetchall()}

# Build lookup maps
group_id_to_name = get_id_name_map('api_grouplist', 'id', 'group_name')
team_id_to_name = get_id_name_map('api_teamlist', 'id', 'team_name')
subteam_id_to_name = get_id_name_map('api_subteamlist', 'id', 'subteam_name')

# Get data from MySQL
with conn.cursor() as cur:
    cur.execute(f"SELECT * FROM {table_name}")
    rows = cur.fetchall()
    columns = [desc[0] for desc in cur.description]

# Add new columns for names
columns += [
    'access_level_names',
    'team_access_level_names',
    'subteam_access_level_names',
]

def ids_to_names(ids_str, id_to_name):
    if not ids_str:
        return ''
    ids = [i.strip() for i in ids_str.split(',') if i.strip()]
    names = [id_to_name.get(i, i) for i in ids]
    return ','.join(names)

augmented_rows = []
for row in rows:
    row = list(row)
    col_idx = {col: i for i, col in enumerate(columns) if col not in ('access_level_names','team_access_level_names','subteam_access_level_names')}
    access_level_ids = row[col_idx['access_level']] if 'access_level' in col_idx else ''
    team_access_level_ids = row[col_idx['team_access_level']] if 'team_access_level' in col_idx else ''
    subteam_access_level_ids = row[col_idx['subteam_access_level']] if 'subteam_access_level' in col_idx else ''
    row.append(ids_to_names(access_level_ids, group_id_to_name))
    row.append(ids_to_names(team_access_level_ids, team_id_to_name))
    row.append(ids_to_names(subteam_access_level_ids, subteam_id_to_name))
    augmented_rows.append(row)
    print(row)

# Prepare insert statement for PostgreSQL
placeholders = ', '.join(['%s'] * len(columns))
columns_str = ', '.join(columns)
insert_query = f"INSERT INTO {postgre_table_name} ({columns_str}) VALUES ({placeholders})"

# Insert only rows that do not exist in PostgreSQL (by email)
inserted_count = 0
with postgre_conn.cursor() as pg_cur:
    # Get all existing emails in the target table
    pg_cur.execute(f"SELECT email FROM {postgre_table_name}")
    existing_emails = set(row[0] for row in pg_cur.fetchall())

    email_idx = columns.index('email') if 'email' in columns else None
    if email_idx is None:
        raise Exception("'email' column not found in columns list.")

    for row in augmented_rows:
        email = row[email_idx]
        if email in existing_emails:
            print(f"Skipping existing email: {email}")
            continue
        converted_row = tuple(convert(value) for value in row)
        pg_cur.execute(insert_query, converted_row)
        print(f"Inserted row: {converted_row}")
        inserted_count += 1
    postgre_conn.commit()

print(f"Inserted {inserted_count} new rows from MySQL to PostgreSQL.")

conn.close()
postgre_conn.close()