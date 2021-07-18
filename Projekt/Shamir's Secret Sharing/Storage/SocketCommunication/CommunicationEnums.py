from enum import Enum

class CommunicationEnums(Enum):
    SENDING = "sending"
    REQUESTING = "requesting"
    DELETE = 'delete'
    OK = "OK"
    ENCODING = 'utf-8'
    ERROR = 'ERROR'
    CLOSE = 'CLOSE'