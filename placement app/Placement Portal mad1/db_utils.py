import sqlite3
import os
from flask import current_app, g
from config import Config

def get_db_connection():
    if 'db' not in g:
        instance_path = os.path.dirname(Config.DATABASE)
        if not os.path.exists(instance_path):
            os.makedirs(instance_path)
            
        g.db = sqlite3.connect(
            Config.DATABASE,
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row
    return g.db

def query_db(query, args=(), one=False):
    cur = get_db_connection().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv

def insert_db(query, args=()):
    db = get_db_connection()
    cur = db.execute(query, args)
    db.commit()
    last_id = cur.lastrowid
    cur.close()
    return last_id
