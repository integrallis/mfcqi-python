import hashlib
import os
import pickle


class Runner:
    def run(self, name):
        os.system("ls " + name)

    def find(self, cursor, name):
        cursor.execute("SELECT * FROM users WHERE name = '" + name + "'")

    def digest(self, data):
        return hashlib.md5(data).hexdigest()

    def load(self, stream):
        return pickle.load(stream)
