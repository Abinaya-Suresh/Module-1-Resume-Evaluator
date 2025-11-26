from motor.motor_asyncio import AsyncIOMotorClient
import asyncio

async def test_connection():
    client = AsyncIOMotorClient("mongodb://localhost:27017")
    db = client["resume_evaluator"]
    print(await db.list_collection_names())

asyncio.run(test_connection())
