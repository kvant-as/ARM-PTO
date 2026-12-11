import os

from dotenv import load_dotenv
from sqlalchemy import URL

load_dotenv()


class Config:
    SECRET_KEY = os.environ["SECRET_KEY"]

#ВРЕМЕННО
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")
#ВРЕМЕННО
                    #ПОТОМ
    # SQLALCHEMY_DATABASE_URI = URL.create(
    #     drivername="postgresql+psycopg",
    #     username=os.environ["DB_USER"],
    #     password=os.environ["DB_PASSWORD"],
    #     host=os.environ["DB_HOST"],
    #     port=int(os.environ["DB_PORT"]),
    #     database=os.environ["DB_NAME"]
    # )
                
                  
    SQLALCHEMY_TRACK_MODIFICATIONS = False