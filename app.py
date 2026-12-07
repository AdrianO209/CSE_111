import sqlite3
from sqlite3 import Error
from typing import final


def openConnection(_dbFile):
    conn = None

    try:
        conn = sqlite3.connect(_dbFile)
        print(f"Successfully Connected to {_dbFile}")
    except Error as e:
        print(e)

    return conn


def closeConnection(_conn, _dbFile):
    try:
        _conn.close()
        print(f"Successfully Closed Connection to {_dbFile}")
    except Error as e:
        print(e)


def main():
    db = "dbase.sqlite3"

    conn = openConnection(db)

    if conn is not None:
        try:
            with conn:
                pass
        finally:
            closeConnection(conn, db)


if __name__ == "__main__":
    main()
