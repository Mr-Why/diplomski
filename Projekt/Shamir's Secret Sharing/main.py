from Shamir import Shamir 
from Storage.FolderClient import FolderClient
from Storage.DropboxClient import DropboxClient
from Storage.SocketClient import SocketClient

from tkinter import *
from tkinter.filedialog import askopenfilename, askdirectory

import random
import os
import threading
from shutil import copyfile
import sys

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

import webbrowser


class Watcher:
    def __init__(self, directory_to_watch, window):
        self.observer = Observer()
        self.directory_to_watch= directory_to_watch
        self.window = window

    def run(self):
        event_handler = Handler(self.window)
        self.observer.schedule(event_handler, self.directory_to_watch, recursive=True)
        self.observer.start()
        
    def stop(self):
        self.observer.stop()
        self.observer.join()

class Handler(FileSystemEventHandler):
    def __init__(self, window):
        super().__init__()
        self.window=window

    def on_any_event(self, event):
        basename = os.path.basename(event.src_path)
        if event.is_directory or basename[0] == '.':
            return None
        
        elif event.event_type == 'created' and not basename[0] == '_':
            self.window.send_file(event.src_path)
            self.window.populate_files()

        elif event.event_type == 'deleted':
            self.window.delete_remote_shares(basename)
            self.window.populate_files()


        elif event.event_type == 'modified' and not basename[0] == '_':
            self.window.delete_remote_shares(basename)
            self.window.send_file(event.src_path)
            self.window.populate_files()

class ShamirWindow:
    _AWAY_PREFIX = "_away_"
    _CLIENTS_PREFIX = ".clients_"
    _MOUSE_LEFT_CLICK = "<Button-1>"

    def send_file(self, path):

        filename = os.path.basename(path)
        cl_file_path = os.path.join(self.watched_folder, self._CLIENTS_PREFIX+filename)
        if os.path.exists(cl_file_path):
            return

        f = open(path, 'rb')
        byte_f = f.read()
        
        size = len(byte_f)
        shares_id = []
        clients = self.load_clients()

        for client in clients:
            shares_id.append(client.id)

        shares = Shamir.make_shares(byte_f, self.min_shares, shares_id)
        
        for client in clients:
            client.send_share(shares[client.id], size, filename)
        copyfile(self.clientlist_path, cl_file_path)

        for client in clients:
            client.close()

    def delete_remote_shares(self, filename):
        if filename.startswith(self._AWAY_PREFIX):
            filename = filename[len(self._AWAY_PREFIX):]
            if os.path.exists(os.path.join(self.watched_folder, filename)):
                return
        elif os.path.exists(os.path.join(self.watched_folder, self._AWAY_PREFIX+filename)):
            return
        
        t1 = os.path.join(self.watched_folder, self._CLIENTS_PREFIX+filename)
        t2 = os.path.join(self.watched_folder, self._AWAY_PREFIX+filename)
        if os.path.exists(t1):
            clients = self.load_clients(t1)
            os.remove(t1)
        if os.path.exists(t2):
            clients = self.load_clients(t2)
            os.remove(t2)
        
        for client in clients:
            client.delete_share(filename)
            client.close()



    def retrieve_file(self, parent, filename):
        if parent != None:
            parent.destroy()
        
        away_path = os.path.join(self.watched_folder, self._AWAY_PREFIX+filename)
        clients = self.load_clients(away_path)

        shares = {}
        

        for client in clients:
            try:
                share, size = client.receive_share(filename)
                shares[client.id] = share
            except FileNotFoundError:
                self.share_missing_popup(client.id)
        
        if not len(clients) >= self.min_shares:
            self.share_missing_popup(None)
            return
        
        recovered, corruption, bad_key = Shamir.recover_secret(shares, size, self.min_shares)

        if corruption:
            self.corrupted_file_popup(recovered != None, bad_key)
        
        if recovered != None:
            filepath = os.path.join(self.watched_folder, filename)
            f1 = open(filepath,'wb')
            f1.write(recovered)
            f1.close()

            os.remove(away_path)
        self.populate_files()
        
        for client in clients:
            client.close()



    def choose_file(self, field):
        filename = askopenfilename()
        field.delete(0, END)
        field.insert(0, filename)

    def choose_folder(self, field):
        folder_path = askdirectory()
        field.delete(0, END)
        field.insert(0, folder_path)

    def populate_clients(self):
        self.client_frame.destroy()
        self.client_frame = Frame(self.main_window, height = 100, width = 50)
        self.client_frame.grid(row=2, column=0, sticky=W,columnspan=2)
        
        client_f = open(self.clientlist_path,"r")
        clients = client_f.readlines()
        client_f.close()
               
        for row, c in enumerate(clients):
            if row%2 == 0:
                bg = "grey"
            else:
                bg = "white"
            c_label = Label(self.client_frame, text=c, bg=bg, width = 50)
            c_label.bind(self._MOUSE_LEFT_CLICK, lambda e, c=c: self.client_popup(c))
            c_label.grid(row=row, column=0, sticky=W)

    def populate_files(self):
        self.files_frame.destroy()
        self.files_frame = Frame(self.main_window, height = 100, width = 50)
        self.files_frame.grid(row=2, column=3, sticky=W, rowspan = 5)
        
        files = os.listdir(self.watched_folder)        
        row = 0
        for f in files:
            if f[0] ==".":
                continue
            if row%2 == 0:
                bg = "grey"
            else:
                bg = "white"
            f_label = Label(self.files_frame, text=f, bg=bg, width = 50)
            f_label.bind(self._MOUSE_LEFT_CLICK, lambda _, f=f: self.file_popup(f))
            f_label.grid(row=row, column=0, sticky=W)
            row+=1

    def corrupted_file_popup(self, file_recovered, bad_key):
        popup = Toplevel()
        popup.wm_geometry("450x150")
        popup.wm_title("Warning!!")

        popup_text = "There has been a corruption detected while recovering,\n"
        if file_recovered:
            popup_text += "the file has been recovered,\nbut "
        else:
            popup_text += "the file has not been recovered!!\nIt is because "
        if bad_key != None:
            popup_text += "client with id {} holds a corrupted file!".format(str(bad_key))
        else:
            popup_text += "at least one unidentified client holds a corrupted file!"
        
        l = Label(popup, text=popup_text)
        l.place(in_=popup, anchor="n", relx=.5, rely=0.1)

        ok_b = Button(popup, text ="OK", command = lambda:popup.destroy())
        ok_b.place(in_=popup, anchor="c", relx=.5, rely=.75)

    def share_missing_popup(self, bad_key):
        popup = Toplevel()
        popup.wm_geometry("450x150")
        popup.wm_title("Warning!!")

        if bad_key != None:
            popup_text = "Client with id {} is missing a requested file!".format(bad_key)
        else:
            popup_text = "There are not enough shares with requested file!"
        
        l = Label(popup, text=popup_text)
        l.place(in_=popup, anchor="n", relx=.5, rely=0.1)

        ok_b = Button(popup, text ="OK", command = lambda:popup.destroy())
        ok_b.place(in_=popup, anchor="c", relx=.5, rely=.75)

    def add_client_popup(self):
        popup = Toplevel()
        popup.wm_geometry("300x200")
        popup.wm_title("Add Client")
        socket_b = Button(popup, text ="New Socket Client", command = lambda: self.add_socket_client_popup(popup))
        socket_b.place(in_=popup, anchor="c", relx=.5, rely=.25)

        folder_b = Button(popup, text ="New Folder Client", command = lambda: self.add_folder_client_popup(popup))
        folder_b.place(in_=popup, anchor="c", relx=.5, rely=.5)

        dropbox_b = Button(popup, text ="New Dropbox client", command = lambda: self.add_dropbox_client_popup(popup))
        dropbox_b.place(in_=popup, anchor="c", relx=.5, rely=.75)
    
    def add_folder_client_popup(self, parent):
        parent.destroy()
        popup = Toplevel()
        popup.wm_geometry("400x100")
        popup.wm_title("Add Folder Client")
        folder = Entry(popup)
        folder.grid(row=0, column=0, sticky=W)
        Button(popup, text="Choose folder",
            command=lambda: self.choose_folder(folder)).grid(row=0, column=1, sticky=W) 
        Button(popup, text="Confirm choice",
            command=lambda: self.add_folder(popup, folder.get())).grid(row=2, column=0, sticky=W) 
    
    def add_folder(self, parent, path):
        parent.destroy()
        client_f = open(self.clientlist_path,"a")
        client_id = self.get_new_id()
        client_f.write("\nFolder "+ path + " " + str(client_id))
        client_f.close()
        c = FolderClient(path, client_id)
        c.close()
        self.populate_clients() 

    def add_socket_client_popup(self, parent):
        parent.destroy()
        popup = Toplevel()
        popup.wm_geometry("400x100")
        popup.wm_title("Add Socket Client")
        ip = Entry(popup)
        ip.grid(row=0, column=0, sticky=W)
        Button(popup, text="Confirm ip address",
            command=lambda: self.add_socket_server(popup, ip.get())).grid(row=0, column=1, sticky=W) 
        
    def add_socket_server(self, parent, ip):
        parent.destroy()
        client_f = open(self.clientlist_path,"a")
        client_id = self.get_new_id()
        client_f.write("\nSocket "+ ip + " " + str(client_id))
        client_f.close()
        adress, port = ip.split(":")
        c = SocketClient(int(port), adress, client_id)
        c.close()
        self.populate_clients() 

    def add_dropbox_client_popup(self, parent, client = None):
        new = False
        if client == None:
            new = True
            client_id = self.get_new_id()
            client = DropboxClient(client_id)
            parent.destroy()
        authorize_url = client.get_authorize_url()

        popup = Toplevel()
        popup.wm_geometry("400x150")
        popup.wm_title("Add Dropbox Client")
        message = "1. Go to: " + authorize_url + "\n" \
        + "2. Click \"Allow\" (you might have to log in first).\n" \
        + "3. Copy the authorization code here: "
        textbox = Text(popup, height = 5, width = 50)
        textbox.grid(row=0, column=0, sticky=W,columnspan=2)
        textbox.insert(END, message)
        textbox.bind("<Key>", lambda _: "break")
        textbox.bind(self._MOUSE_LEFT_CLICK, lambda _: webbrowser.open(authorize_url))
        auth_code = Entry(popup)
        auth_code.grid(row=1, column=0, sticky=W)
        Button(popup, text="Confirm authorization",
            command=lambda: self.add_dropbox_server(popup, auth_code.get(), client, new)).grid(row=1, column=1, sticky=W) 
        
    def add_dropbox_server(self, parent, auth_code, dbclient, new):
        parent.destroy()
        dbclient.authorize(auth_code)
        email = dbclient.email
        if new:
            client_f = open(self.clientlist_path,"a")
            client_f.write("\nDropbox "+ email + " " + str(dbclient.id))
            client_f.close()
        c = dbclient
        c.close()
        self.populate_clients() 
        
    
    def delete_client(self, parent, client):
        parent.destroy()
        client_f = open(self.clientlist_path,"r+")
        clients = client_f.read().splitlines()
        client_f.seek(0)
        client_f.truncate()
        clients.remove(client)
        client_f.write("\n".join(clients))  
        client_f.close()
        self.populate_clients()

    def client_popup(self, client):
        popup = Toplevel()
        popup.wm_geometry("300x100")
        popup.wm_title(client)
        
        l = Label(popup, text="Delete client?")
        l.pack(fill="both")
        b = Button(popup, text ="yes", command = lambda: self.delete_client(popup, client))
        b.place(in_=popup, anchor="c", relx=.5, rely=.5)
        
    
    def file_popup(self, file_name):
        popup = Toplevel()
        popup.wm_geometry("150x100")
        popup.wm_title("File menu")
        if file_name.startswith(self._AWAY_PREFIX):
            l = Label(popup, text="Retrieve away file?")
            l.pack(fill="both")
            file_name = file_name[len(self._AWAY_PREFIX):]
            b = Button(popup, text ="yes", command = lambda: self.retrieve_file(popup, file_name))
            b.place(in_=popup, anchor="c", relx=.5, rely=.5)
        else:
            l = Label(popup, text="Delete local file?")
            l.pack(fill="both")
            b = Button(popup, text ="yes", command = lambda: self.delete_file(popup, file_name))
            b.place(in_=popup, anchor="c", relx=.5, rely=.5)

    
    def delete_file(self, parent, filename):
        parent.destroy()
        full_path = os.path.join(self.watched_folder, filename)
        t1= os.path.join(self.watched_folder, self._CLIENTS_PREFIX+filename)
        t2= os.path.join(self.watched_folder, self._AWAY_PREFIX+filename)
        copyfile(t1,t2)
        #os.rename(t1,t2)

        os.remove(full_path)
        self.populate_files()


    def get_new_id(self):
        client_f = open(self.clientlist_path,"r")
        clients = client_f.readlines()
        client_f.close()
        id_list = [int(x.split()[2].strip()) for x in clients]

        n_id = random.randint(1, 999)
        while n_id in id_list:
            n_id = random.randint(1, 999)
        
        return n_id
        
        

    def on_close(self):
        self.main_window.destroy()
        self.watcher.stop()
        self.watcher_thread.join()

    def load_clients(self, client_file = None):
        if client_file == None:
            client_file = self.clientlist_path
        client_f = open(client_file,"r")
        client_lines = client_f.readlines()
        client_f.close()
        clients = []
        for l in client_lines:
            client_type, location, client_id = l.split()
            client_id = int(client_id)
            if client_type == "Folder":
                clients.append(FolderClient(location, client_id))
            elif client_type == "Dropbox":
                dbClient = DropboxClient(client_id, location)
                if dbClient.authorized:
                    clients.append(dbClient)
                else:
                    self.add_dropbox_client_popup(self, dbClient)
            elif client_type == "Socket":
                adress, port = location.split(":")
                clients.append(SocketClient(int(port), adress, client_id))
        return clients

    def send_new_files(self):
        files = os.listdir(self.watched_folder)
        for filename in files:
            if filename[0] == "." or filename[0] == "_":
                continue

            away_f =  os.path.join(self.watched_folder, self._AWAY_PREFIX+filename)
            client_f =  os.path.join(self.watched_folder, self._CLIENTS_PREFIX+filename)
            if os.path.exists(away_f) or os.path.exists(client_f):
                continue

            path = os.path.join(self.watched_folder, filename)
            self.send_file(path)

    def __init__(self, main_window, watched_folder):
        self.watched_folder = watched_folder#"./testfiles"
        self.min_shares = 2

        main_window.protocol("WM_DELETE_WINDOW", self.on_close)

        self.clientlist_path="./Data/clientlist"

        self.watcher = Watcher(self.watched_folder, self)
        self.watcher_thread = threading.Thread(target = self.watcher.run)
        self.watcher_thread.start()

        self.send_new_files()

        self.main_window = main_window
        main_window.title("Shamir system")

        main_window.grid_rowconfigure(3, minsize=20)

        label = Label(main_window, text="Clients:")
        label.grid(row=1, column=0, sticky=W)

        main_window.grid_columnconfigure(2, minsize=20)

        self.client_frame = Frame()
        self.populate_clients()
        b = Button(main_window, text ="Add Client", command = self.add_client_popup)
        b.grid(row=3, column=0, sticky=W)


        label = Label(main_window, text="Files:")
        label.grid(row=1, column=3, sticky=W)
        self.files_frame = Frame()
        self.populate_files()

        

if __name__ == '__main__':

    root = Tk()
    my_gui = ShamirWindow(root, sys.argv[1])
    root.mainloop()