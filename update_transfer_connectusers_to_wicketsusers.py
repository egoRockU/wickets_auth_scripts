'''
This script is used to transfer new data from connect_users to wickets_user table.
It will insert the data to wickets_users only if the email is does not exist yet.
'''

import psycopg2
import json

# Database connection parameters
DB_HOST = 'host'
DB_PORT = 'port'
DB_NAME = 'name'
DB_USER = 'user'
DB_PASSWORD = 'password'

# Connect to PostgreSQL database
def get_connection():
    conn = psycopg2.connect(
        host=DB_HOST,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        port=DB_PORT
    )
    return conn

def parse_names(names):
    """Parse the JSON or text representation of names into a Python list."""
    if names is None:
        return []
    try:
        # Try to parse as JSON
        return json.loads(names)
    except json.JSONDecodeError:
        # If it fails, fallback to splitting by comma
        return [name.strip() for name in names.split(',')]

def get_ids_by_names(cur, table_name, id_column, name_column, names, extra_condition_column=None, extra_condition_value=None):
    """Get IDs from the database table based on the provided names."""
    ids = []
    for name in names:
        query = f"SELECT {id_column} FROM {table_name} WHERE {name_column} = %s"
        params = [name]
        if extra_condition_column and extra_condition_value is not None:
            query += f" AND {extra_condition_column} = %s"
            params.append(extra_condition_value)

        cur.execute(query, params)
        result = cur.fetchone()
        if result:
            ids.append(result[0])
    return ids

def transfer_users(conn):
    """Transfer users from connect_users to wickets_user with additional checks and transformations."""
    with conn.cursor() as cur:
        # Fetch users from connect_users
        # Select specified fields from connect_users
        cur.execute("""
            SELECT password, google_oauth, is_superuser, email, username, first_name, last_name, is_active, is_staff, is_admin, date_joined,access_level_names, team_access_level_names, subteam_access_level_names
            FROM connect_users
        """)
        users = cur.fetchall()

        # Insert data into wickets_user only if email does not exist
        cur.execute("SELECT email FROM wickets_user")
        existing_emails = set(row[0] for row in cur.fetchall())

        for user in users:
            (
                password, google_oauth, is_superuser, email, username, first_name, last_name,
                is_active, is_staff, is_admin, date_joined,
                access_level_names, team_access_level_names, subteam_access_level_names
            ) = user

            if email in existing_emails:
                print(f"Skipping existing email: {email}")
                continue

            # Convert smallint (0/1) to boolean for the three fields
            google_oauth_bool = bool(google_oauth)
            is_superuser_bool = bool(is_superuser)
            is_active_bool = bool(is_active)
            is_staff_bool = bool(is_staff)
            is_admin_bool = bool(is_admin)

            # Convert JSON/text fields to Python lists if needed
            space_names = parse_names(access_level_names)
            folder_names = parse_names(team_access_level_names)
            list_names = parse_names(subteam_access_level_names)

            # Get space_ids for each space_name
            wickets_space_ids = get_ids_by_names(cur, 'wickets_space_name', 'space_id', 'space_name', space_names)

            # Get folder_ids for each combination of space_id and folder_name
            wickets_folder_ids = []
            for space_id in wickets_space_ids:
                for folder_name in folder_names:
                    ids = get_ids_by_names(cur, 'wickets_folder_name', 'folder_id', 'folder_name', [folder_name], 'space_id', space_id)
                    wickets_folder_ids.extend(ids)

            # Get list_ids for each combination of folder_id and list_name
            wickets_list_ids = []
            for folder_id in wickets_folder_ids:
                for list_name in list_names:
                    ids = get_ids_by_names(cur, 'wickets_list_name', 'list_id', 'list_name', [list_name], 'folder_id', folder_id)
                    wickets_list_ids.extend(ids)

            # Insert into wickets_user, adding the new fields
            cur.execute(
                """
                INSERT INTO wickets_user (
                    password, google_oauth, is_superuser, email, username, first_name, last_name,
                    is_active, is_staff, is_admin, date_joined,
                    connect_account_names, connect_team_names, connect_subteam_names,
                    wickets_space_names, wickets_folder_names, wickets_list_names,
                    wickets_space_ids, wickets_folder_ids, wickets_list_ids
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (username) DO NOTHING
                """,
                (
                    password, google_oauth_bool, is_superuser_bool, email, username, first_name, last_name,
                    is_active_bool, is_staff_bool, is_admin_bool, date_joined,
                    json.dumps(space_names), json.dumps(folder_names), json.dumps(list_names),
                    json.dumps(space_names), json.dumps(folder_names), json.dumps(list_names),
                    json.dumps(wickets_space_ids), json.dumps(wickets_folder_ids), json.dumps(wickets_list_ids)
                )
            )
        conn.commit()
        print(f"Transferred {len([u for u in users if u[3] not in existing_emails])} new users from connect_users to wickets_user.")

if __name__ == "__main__":
    conn = get_connection()
    transfer_users(conn)