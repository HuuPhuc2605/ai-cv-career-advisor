"""Read-only cloud preflight. Prints column availability only, never records or credentials."""
from pathlib import Path
from dotenv import dotenv_values
from cvision_runtime.backend import Backend, PersistenceError

root = Path(__file__).resolve().parents[2]
env = dotenv_values(root/'services/4.document_parser-service/.env')
store = Backend(env['SUPABASE_URL'], env['SUPABASE_SECRET_KEY'])
checks = {
 'skills':'id,name,category,description',
 'careers':'id,title,esco_occupation_uri',
 'career_skills':'career_id,skill_id,relation_type',
 'matcher_catalog_versions':'id,career_id,version,review_status,data',
 'profiles':'id,full_name',
 'user_access_controls':'user_id,role,blocked,version',
 'matcher_admin_drafts':'id,edit_version,status',
}
try:
    for table, columns in checks.items():
        try:
            store.rows(table,select=columns,limit='0')
            print(table + ': columns available')
        except PersistenceError as error:
            print(table + ': unavailable ('+str(error.status)+', '+error.code+')')
finally:
    store.http.close()
