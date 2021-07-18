from .SocketCommunication.SocketHelper import *
from .SocketCommunication.CommunicationEnums import CommunicationEnums as comm
import math

class SocketClient():
    def __init__(self, port, adress, id):
        self.helper=SocketHelper(SocketType.CLIENT, port, adress)
        self.helper.connect()
        self.id = id

    def send_share(self, data, original_size, filename):
        """send byte data representing file made from blocks of shares to server"""
        msg = [comm.SENDING.value, filename, str(original_size)]
        msg = "#".join(msg)
        self.helper.send_string(msg, comm.ENCODING.value)

        msg = self.helper.receive_string(comm.ENCODING.value)
        if (msg != comm.OK.value):
            self.helper.send_string(comm.CLOSE.value, comm.ENCODING.value)
            raise ValueError("sending failed")

        self.helper.send_bytes(data)

        msg = self.helper.receive_string(comm.ENCODING.value)
        if (msg != comm.OK.value):
            self.helper.send_string(comm.CLOSE.value, comm.ENCODING.value)
            raise ValueError("sending failed")

    def receive_share(self, filename):
        """receive byte data representing file made from blocks of shares to server specified in helper class
        original_size variable is used to return valeue of original file to main"""

        msg = [comm.REQUESTING.value, filename]
        msg = "#".join(msg)
        self.helper.send_string(msg, comm.ENCODING.value)
        msg = self.helper.receive_string(comm.ENCODING.value)
        if (msg == comm.ERROR.value):
            raise FileNotFoundError
        original_size = self.helper.receive_int()

        self.helper.send_string(comm.OK.value, comm.ENCODING.value)

        byte_array = self.helper.receive_bytes()

        self.helper.send_string(comm.OK.value, comm.ENCODING.value)
        
        return byte_array, original_size

    
    def delete_share(self, filename):
        msg = [comm.DELETE.value, filename]
        msg = "#".join(msg)
        self.helper.send_string(msg, comm.ENCODING.value)

        msg = self.helper.receive_string(comm.ENCODING.value)
        if (msg != comm.OK.value):
            self.helper.send_string(comm.CLOSE.value, comm.ENCODING.value)
            raise ValueError("delete failed")

    def close(self):
        """close socket used by the helper class"""
        self.helper.send_string(comm.CLOSE.value, comm.ENCODING.value)

        msg = self.helper.receive_string(comm.ENCODING.value)
        if (msg != comm.OK.value):
            raise ValueError("closing failed")
        self.helper.close()
        
        