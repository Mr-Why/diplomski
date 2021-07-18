import threading
import socket
import os
import sys
from SocketCommunication.SocketHelper import *
from SocketCommunication.CommunicationEnums import CommunicationEnums as comm



def thread_function(port):
    helper = None
    try:
        while True:
            print(port)
            helper = SocketHelper(SocketType.SERVER, port, '')
            print (helper.my_adress)
            helper.start()
            print (helper.other_adress)

            files = {}

            close = False
            while not close:
                command = helper.receive_string(comm.ENCODING.value).split("#")
                print(command)

                if (command[0] == comm.SENDING.value):
                    name = command[1]
                    size = int(command[2])
                    helper.send_string(comm.OK.value, comm.ENCODING.value)

                    bytes_file = helper.receive_bytes()
                    helper.send_string(comm.OK.value, comm.ENCODING.value)
                    files[name] = (size, bytes_file)
                    
                elif (command[0] == comm.REQUESTING.value):
                    name = command[1]
                    if not (name in files):
                        helper.send_string(comm.ERROR.value, comm.ENCODING.value)
                        break
                    
                    helper.send_string(comm.OK.value, comm.ENCODING.value)
                    size, bytes_file = files[name]
                    helper.send_int(size)
                    message = helper.receive_string(comm.ENCODING.value)
                    if message != comm.OK.value:
                        helper.send_string(comm.ERROR.value, comm.ENCODING.value)
                        break
                    helper.send_bytes(bytes_file)

                elif (command[0] == comm.DELETE.value):
                    name = command[1]
                    print("delete: "+name)
                    files.pop(name, None)
                    helper.send_string(comm.OK.value, comm.ENCODING.value)

                elif (command[0] == comm.CLOSE.value):
                    print("closing", port)
                    helper.send_string(comm.OK.value, comm.ENCODING.value)
                    helper.close()
                    close = True
    except KeyboardInterrupt:
        try:
            helper.close()
        finally:
            pass
    except Exception as e:
        raise e

ports = range(4442,4443)
for p in ports:
    x = threading.Thread(target=thread_function, args=(p,))
    x.start()
