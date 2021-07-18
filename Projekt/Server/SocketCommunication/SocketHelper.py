import socket
import os
from enum import Enum

_ERROR_MESSAGE = "socket connection broken"
class SocketType(Enum):
    SERVER = 0
    CLIENT = 1

class SocketHelper:
    def __init__(self, socket_type, port, adress = ''):
        self._INT_SIZE = 4
        self.port = port
        self.type = socket_type
        self.other_adress = adress
        if socket_type == SocketType.SERVER:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.my_adress = adress
    
    def connect(self):
        if self.type == SocketType.CLIENT:
            self.other_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.other_socket.connect((self.other_adress, self.port))
        else:
            raise RuntimeError("wrong socket type")
    
    def start(self):
        if self.type == SocketType.SERVER:
            self.server_socket.bind((self.my_adress, self.port))
            self.server_socket.listen()
            (self.other_socket, other_address) = self.server_socket.accept()
            self.other_adress = other_address
        else:
            raise RuntimeError("wrong socket type")
    


        
    def receive_bytes(self):
        chunks = bytearray()
        bytes_recd = 0
        msg_len = self._INT_SIZE
        while bytes_recd < msg_len:
            chunk = self.other_socket.recv(min(msg_len - bytes_recd, 2048))
            if chunk == b'':
                raise RuntimeError(_ERROR_MESSAGE)
            chunks+=chunk
            bytes_recd = bytes_recd + len(chunk)
        bytes_len = int.from_bytes(chunks, byteorder='little')

        chunks = bytearray()
        bytes_recd = 0
        while bytes_recd < bytes_len:
            chunk = self.other_socket.recv(min(bytes_len - bytes_recd, 2048))
            if chunk == b'':
                raise RuntimeError(_ERROR_MESSAGE)
            chunks+=chunk
            bytes_recd = bytes_recd + len(chunk)
        return chunks

    def send_bytes(self, bytes_message):
        msg_len_b = len(bytes_message).to_bytes(self._INT_SIZE, "little")
        totalsent = 0
        while totalsent < len(msg_len_b):
            sent = self.other_socket.send(msg_len_b[totalsent:])
            if sent == 0:
                raise RuntimeError(_ERROR_MESSAGE)
            totalsent = totalsent + sent

        totalsent = 0
        while totalsent < len(bytes_message):
            sent = self.other_socket.send(bytes_message[totalsent:])
            if sent == 0:
                raise RuntimeError(_ERROR_MESSAGE)
            totalsent = totalsent + sent

    def send_string(self, message, encoding):
        self.send_bytes(message.encode(encoding))

    def receive_string(self, encoding):
        return self.receive_bytes().decode(encoding)

    def send_int(self, number):
        self.send_bytes(number.to_bytes(self._INT_SIZE, byteorder='little'))

    def receive_int(self):
        return int.from_bytes(self.receive_bytes(), 'little')

    def close(self):
        if self.type == SocketType.SERVER:
            self.server_socket.close()
        self.other_socket.close()
        


