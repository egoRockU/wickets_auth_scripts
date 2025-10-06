'''
This script will transfer the useful data from connect_users table(copy of users table from connect) into
wickets_user table. The wickets_user table is the one wickets will be use for handling users and authentication.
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
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )
    return conn

def get_ids_by_names(cur, table, id_field, name_field, names, extra_condition=None, extra_value=None):
    ids = []
    for name in names:
        if extra_condition:
            cur.execute(
                f"SELECT {id_field} FROM {table} WHERE {name_field} = %s AND {extra_condition} = %s",
                (name, extra_value)
            )
        else:
            cur.execute(
                f"SELECT {id_field} FROM {table} WHERE {name_field} = %s",
                (name,)
            )
        result = cur.fetchone()
        if result:
            ids.append(result[0])
    return ids

def parse_names(val):
    if not val or not isinstance(val, str) or not val.strip():
        return []
    return [v.strip() for v in val.split(',') if v.strip()]

def transfer_data():
    conn = get_connection()
    cur = conn.cursor()
    try:
        # Select specified fields from connect_users
        cur.execute("""
            SELECT password, google_oauth, is_superuser, email, username, first_name, last_name, is_active, is_staff, is_admin, date_joined,access_level_names, team_access_level_names, subteam_access_level_names
            FROM connect_users
        """)
        users = cur.fetchall()

        # Insert data into wickets_user
        for user in users:
            (
                password, google_oauth, is_superuser, email, username, first_name, last_name,
                is_active, is_staff, is_admin, date_joined,
                access_level_names, team_access_level_names, subteam_access_level_names
            ) = user

            print(user)
            # Convert smallint (0/1) to boolean for the three fields
            google_oauth_bool = bool(google_oauth)
            is_superuser_bool = bool(is_superuser)
            is_active_bool = bool(is_active)
            is_staff_bool = bool(is_staff)
            is_admin_bool = bool(is_admin)

            # Convert JSON/text fields to Python lists if needed
            # space_names = access_level_names if access_level_names else []
            # folder_names = team_access_level_names if team_access_level_names else []
            # list_names = subteam_access_level_names if subteam_access_level_names else []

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
        print(f"Transferred {len(users)} users from connect_users to wickets_user.")
    except Exception as e:
        print(f"Error: {e}")
        conn.rollback()
    finally:
        cur.close()
        conn.close()

if __name__ == "__main__":
    transfer_data()
