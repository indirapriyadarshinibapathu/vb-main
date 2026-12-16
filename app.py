import os
from flask import Flask, render_template, request, jsonify, redirect, url_for, make_response
from pymongo import MongoClient
from bson.objectid import ObjectId
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import uuid
from utils import recommend_bikes

app = Flask(__name__)

sessions = {} # session_id: username

MONGO_URI = os.environ.get('MONGO_URI', "mongodb+srv://admin:admin@outlook.itqomxm.mongodb.net/?retryWrites=true&w=majority&appName=outlook")
DB_NAME = "vahanBazar"

client = MongoClient(MONGO_URI)
db = client[DB_NAME]

bikes_data_collection = db["bikes_data"]
showrooms_collection = db["showrooms"]
used_bikes_collection = db["used_bikes"]
test_rides_collection = db["test_rides"]
users_collection = db["users"]

def get_distinct_brands():
    return sorted(list(set(b['brand'] for b in bikes_data_collection.find().to_list())))

def get_bike_by_id(bike_id):
    for bike in bikes_data_collection.find().to_list():
        if bike['id'] == bike_id:
            return bike
    return None

@app.route('/register', methods=['GET', 'POST'])
def register():
    session_id = request.cookies.get('session_id')
    if session_id and session_id in sessions:
        return redirect('/')
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = users_collection.find_one({'username': username})
        if user:
            print('Username already exists.', 'danger')
            return redirect(url_for('register'))
            
        users_collection.insert_one({
            'username': username,
            'password': password,
            'favourites': []
        })
        
        print('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
        
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    session_id = request.cookies.get('session_id')
    if session_id and session_id in sessions:
        return redirect('/')
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = users_collection.find_one({'username': username})
        
        if user and user['password'] == password: # type: ignore
            session_id = str(uuid.uuid4())
            sessions[session_id] = username
            print('Logged in successfully!', 'success')
            resp = make_response(redirect('/'))
            resp.set_cookie('session_id', session_id)
            return resp
        else:
            print('Invalid username or password.', 'danger')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session_id = request.cookies.get('session_id')
    resp = make_response(redirect('/'))
    if session_id:
        if session_id in sessions:
            del sessions[session_id]  
            resp.delete_cookie('session_id')  
        print('You have been logged out.', 'info')
    return resp

@app.route('/')
def index():
    session_id = request.cookies.get('session_id')
    if not session_id or session_id not in sessions:
        return redirect('/login')
    BIKES_DATA = bikes_data_collection.find().to_list()
    try:
        featured_bikes = BIKES_DATA[:6]
        upcoming_launches = [bike for bike in BIKES_DATA if bike.get('status') == 'upcoming'][:3]
        brands = get_distinct_brands()
        return render_template('index.html', 
                                featured_bikes=featured_bikes, 
                                upcoming_launches=upcoming_launches, 
                                brands=brands)
    except Exception as e:
        print(f"Error on home page: {e}")
        return "An error occurred.", 500

@app.route('/listings')
def listings():
    session_id = request.cookies.get('session_id')
    if not session_id or session_id not in sessions:
        return redirect('/login')
    filtered_bikes = bikes_data_collection.find().to_list()
    brand = request.args.get('brand')
    fuel_type = request.args.get('fuel_type')
    min_price = request.args.get('min_price', type=int)
    max_price = request.args.get('max_price', type=int)
    
    if brand:
        filtered_bikes = [b for b in filtered_bikes if b['brand'] == brand]
    if fuel_type:
        filtered_bikes = [b for b in filtered_bikes if b['fuel_type'] == fuel_type]
    if min_price:
        filtered_bikes = [b for b in filtered_bikes if b['price'] >= min_price]
    if max_price:
        filtered_bikes = [b for b in filtered_bikes if b['price'] <= max_price]

    filtered_bikes = recommend_bikes(filtered_bikes)

    return render_template('listings.html', 
                            bikes=filtered_bikes, 
                            brands=get_distinct_brands(),
                            selected_filters=request.args)

@app.route('/bike/<int:bike_id>')
def product_page(bike_id):
    session_id = request.cookies.get('session_id')
    if not session_id or session_id not in sessions:
        return redirect('/login')
    bike = get_bike_by_id(bike_id)
    if not bike:
        return "Bike not found", 404
    return render_template('product.html', bike=bike)

@app.route('/compare')
def compare():
    session_id = request.cookies.get('session_id')
    if not session_id or session_id not in sessions:
        return redirect('/login')
    bikes_to_compare = []
    bike_ids_str = request.args.get('ids', '')
    
    if bike_ids_str:
        bike_ids = [int(id) for id in bike_ids_str.split(',') if id.isdigit()]
        bikes_to_compare = [get_bike_by_id(id) for id in bike_ids if get_bike_by_id(id)]

    all_bikes_for_selection = [{"id": b["id"], "name": b["name"], "brand": b["brand"]} for b in bikes_data_collection.find().to_list()]
    
    return render_template('compare.html', 
                            bikes_to_compare=bikes_to_compare, 
                            all_bikes=all_bikes_for_selection)

@app.route('/showrooms')
def showrooms():
    session_id = request.cookies.get('session_id')
    if not session_id or session_id not in sessions:
        return redirect('/login')
    return render_template('showrooms.html', showrooms=showrooms_collection.find().to_list())

@app.route('/calculators')
def calculators():
    session_id = request.cookies.get('session_id')
    if not session_id or session_id not in sessions:
        return redirect('/login')
    return render_template('calculators.html')

@app.route('/used_bikes')
def used_bikes():
    session_id = request.cookies.get('session_id')
    if not session_id or session_id not in sessions:
        return redirect('/login')
    all_used_bikes = list(used_bikes_collection.find())
    return render_template('used_bikes.html', current_user=sessions[session_id], used_bikes=all_used_bikes)

@app.route('/sell_bike', methods=['GET', 'POST'])
def sell_bike():
    session_id = request.cookies.get('session_id')
    if not session_id or session_id not in sessions:
        return redirect('/login')
        
    if request.method == 'POST':
        form_data = {
            "seller_username": sessions[session_id],
            "brand": request.form.get('brand'),
            "model": request.form.get('model'),
            "year": request.form.get('year'),
            "kms_driven": request.form.get('kms_driven'),
            "price": request.form.get('price'),
            "owner_name": request.form.get('owner_name'),
            "contact": request.form.get('contact'),
            "location": request.form.get('location'),
            "image_url": request.form.get('image_url'),
            "posted_on": datetime.utcnow()
        }
        used_bikes_collection.insert_one(form_data)
        return redirect(url_for('used_bikes'))
    return render_template('sell_bike.html')

@app.route('/delete_bike')
def _db():
    session_id = request.cookies.get('session_id')
    if not session_id or session_id not in sessions:
        return redirect('/login')
    used_bikes = used_bikes_collection.find_one({'seller_username': sessions[session_id], 'model': request.args.get('bike_id')})
    if not used_bikes:
        return "Error"
    used_bikes_collection.delete_one({'seller_username': sessions[session_id], 'model': request.args.get('bike_id')})
    return "Success"

@app.route('/book_test_ride', methods=['POST'])
def book_test_ride():
    session_id = request.cookies.get('session_id')
    if not session_id or session_id not in sessions:
        return redirect('/login')
    try:
        ride_data = {
            "name": request.form.get('name'),
            "phone": request.form.get('phone'),
            "email": request.form.get('email'),
            "bike_model": request.form.get('bike_model'),
            "showroom_id": request.form.get('showroom'),
            "preferred_date": request.form.get('date'),
            "status": "pending",
            "booked_on": datetime.utcnow()
        }
        test_rides_collection.insert_one(ride_data)
        return jsonify({"success": True, "message": "Test ride booked successfully!"})
    except Exception as e:
        print(f"Error booking test ride: {e}")
        return jsonify({"success": False, "message": "An error occurred."}), 500

@app.route('/get_favourites')
def _gf():
    session_id = request.cookies.get('session_id')
    if not session_id or session_id not in sessions:
        return redirect('/login')
    username = sessions[session_id]
    fav = users_collection.find_one({'username': username})
    return fav['favourites'] if fav else [] 

@app.route('/add_favourite')
def _af():
    session_id = request.cookies.get('session_id')
    if not session_id or session_id not in sessions:
        return redirect('/login')
    bike_id = request.args.get('bike_id')
    if not bike_id:
        return "Error"
    username = sessions[session_id]
    fav = users_collection.find_one({'username': username})
    if not fav:
        return "Error"
    if 'favourites' not in fav:
        fav['favourites'] = []
    if bike_id in fav['favourites']:
        return "Success"
    fav['favourites'].append(bike_id)
    users_collection.update_one({'username': username}, {'$set': {'favourites': fav['favourites']}})
    return "Success"

@app.route('/del_favourite')
def _df():
    session_id = request.cookies.get('session_id')
    if not session_id or session_id not in sessions:
        return redirect('/login')
    bike_id = request.args.get('bike_id')
    if not bike_id:
        return "Error"
    username = sessions[session_id]
    fav = users_collection.find_one({'username': username})
    if not fav:
        return "Error"
    if 'favourites' not in fav:
        fav['favourites'] = []
    if bike_id not in fav['favourites']:
        return "Success"
    fav['favourites'].remove(bike_id)
    users_collection.update_one({'username': username}, {'$set': {'favourites': fav['favourites']}})
    return "Success"

if __name__ == '__main__':
    app.run(debug=True, host="0.0.0.0", port=int(os.getenv("PORT", 5000)))