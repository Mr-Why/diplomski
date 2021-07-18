import dropbox
from dropbox import DropboxOAuth2FlowNoRedirect
import json
import os

class DropboxClient():
    def __init__(self, id, email = ""):
        self._TOKEN_PATH = "Storage/credentials/token-"+email

        self._INT_SIZE = 4
        self.id = id

        if email != None and os.path.exists(self._TOKEN_PATH):
            f = open(self._TOKEN_PATH,"r")
            token = f.read()
            try:
                self.dbx = dropbox.Dropbox(oauth2_access_token=token)
                self.dbx.check_user()
                self.email = self.dbx.users_get_current_account().email
                self.authorized = True
            except dropbox.exceptions.AuthError:
                self.authorized = False
        else:
            self.authorized = False

    def get_authorize_url(self):
        json_f = open("Storage/credentials/dropbox.json","r")
        json_credentials = json_f.read()
        credentials = json.loads(json_credentials)
        json_f.close()

        self.auth_flow = DropboxOAuth2FlowNoRedirect(credentials["APP_KEY"], credentials["APP_SECRET"])

        authorize_url = self.auth_flow.start()
        return authorize_url


    def authorize(self, auth_code, new = True):
        try:
            oauth_result = self.auth_flow.finish(auth_code)
        except Exception as e:
            print('Error: %s' % (e,))
            exit(1)
        token = oauth_result.access_token
        f = open(self._TOKEN_PATH,"w")
        f.write(token)
        f.close()
        self.dbx = dropbox.Dropbox(oauth2_access_token=token)
        self.email = self.dbx.users_get_current_account().email
        self.authorized=True
        return token


    def send_share(self, data, original_size, filename):
        full_data = bytearray(original_size.to_bytes(self._INT_SIZE, byteorder='little'))
        full_data += data
        self.dbx.files_upload(
                bytes(full_data), "/"+filename, dropbox.files.WriteMode.overwrite,
                mute=True)

    def receive_share(self, filename):
        try:
            _, res = self.dbx.files_download("/"+filename)
            full_data = res.content
            original_size = int.from_bytes(full_data[:self._INT_SIZE], 'little')
        except dropbox.exceptions.ApiError as e:
            if e.error == dropbox.files.DownloadError('path', dropbox.files.LookupError('not_found', None)):
                raise FileNotFoundError
            else:
                raise e
            
        return full_data[self._INT_SIZE:], original_size
        
    def delete_share(self, filename):
        try:
            self.dbx.files_delete("/"+filename)
        except dropbox.exceptions.ApiError as e:
            if e.error == dropbox.files.DeleteError('path_lookup', dropbox.files.LookupError('not_found', None)):
                return
            else:
                raise e

    def close(self):
        self.dbx.close()

