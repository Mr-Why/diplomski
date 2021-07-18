import os
class FolderClient():
    def __init__(self, path, id):
        self._INT_SIZE = 4
        self.path = path
        self.id = id

    def send_share(self, data, original_size, filename):
        full_data = bytearray(original_size.to_bytes(self._INT_SIZE, byteorder='little'))
        full_data += data

        full_path = os.path.join(self.path, filename)
        f = open(full_path, 'wb')

        f.write(full_data)
        f.close()

    def receive_share(self, filename):
        full_path = os.path.join(self.path, filename)

        f = open(full_path, 'rb')

        full_data = f.read()
        original_size = int.from_bytes(full_data[:self._INT_SIZE], 'little')
        f.close()

        return full_data[self._INT_SIZE:], original_size

    def delete_share(self, filename):
        full_path = os.path.join(self.path, filename)
        try:
            os.remove(full_path)
        except FileNotFoundError:
            return

    def close(self):
        return
        
        