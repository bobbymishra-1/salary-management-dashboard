from app.database import engine

try:
    with engine.connect() as connection:
        result = connection.exec_driver_sql("SELECT DB_NAME()")
        print("Connected Database:", result.scalar())
        print("SQLAlchemy connection successful!")

except Exception as error:
    print("Database connection failed:")
    print(error)