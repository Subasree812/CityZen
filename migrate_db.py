import pymongo
client = pymongo.MongoClient('mongodb+srv://subasree295_db_user:JRqKGciys0AJSDal@cluster1847.8bn9wo7.mongodb.net/?appName=Cluster1847')
db = client['cityzen_db']
res = db.workers.update_many({}, {'$set': {'points': 0, 'total_ratings': 0, 'rating_sum': 0, 'avg_rating': 0.0}})
print(f'Updated {res.modified_count} workers.')
