from google_auth_oauthlib.flow import InstalledAppFlow
import pickle

SCOPES = ['https://www.googleapis.com/auth/blogger']

# Path to your credentials file
CREDENTIALS_FILE = 'client_secret_1016515597091-2g2b631fkmm24j4n3svu5iukab4nbepb.apps.googleusercontent.com.json'

flow = InstalledAppFlow.from_client_secrets_file(
    CREDENTIALS_FILE,
    SCOPES
)

creds = flow.run_local_server(port=8080)

# Save token
with open('token.pickle', 'wb') as token:
    pickle.dump(creds, token)

print("✅ Token saved to token.pickle!")
print(f"Access Token: {creds.token}")
