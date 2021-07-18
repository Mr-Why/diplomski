from Shamir import Shamir 
from Storage.FolderClient import FolderClient


def send_file(byte_f, clients):
    size = len(byte_f)
    shares_id = []
    for c in clients:
        shares_id.append(c.id)

    shares = Shamir.make_shares(byte_f, 2, shares_id)
    for client in clients:
        client.send_share(shares[client.id], size, "filename")

def retrieve_file(clients):

        shares = {}

        for client in clients:
            share, size = client.receive_share("filename")
            shares[client.id] = share
    

        recovered = Shamir.recover_secret(shares, size, 2)
        return recovered


clients= []

for i in range(4):
    clients.append(FolderClient("./testShards"+str(i+1), (i+1)*13))


f = open("./testfiles/1MB copy", 'rb')
byte_f = f.read()
f.close()

send_file(byte_f, clients)
a, c, k = retrieve_file(clients)

print(byte_f == a, c, k)