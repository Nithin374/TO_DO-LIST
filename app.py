from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from pymongo import MongoClient
from bson.objectid import ObjectId
from datetime import datetime, timedelta
import os

# Load environment variables (optional)
# from dotenv import load_dotenv
# load_dotenv()

app = Flask(__name__)
CORS(app)

# MongoDB Configuration with optimized settings
try:
    # Try to connect to MongoDB with timeout settings
    client = MongoClient(
        'mongodb://localhost:27017/',
        serverSelectionTimeoutMS=2000,  # 2 second timeout
        connectTimeoutMS=2000,
        socketTimeoutMS=2000,
        maxPoolSize=50,
        minPoolSize=10
    )
    # Test connection
    client.server_info()
    db = client['todo_database']
    todos_collection = db['todos']
    users_collection = db['users']
    print("Connected to MongoDB successfully!")
except Exception as e:
    print(f"MongoDB connection failed: {e}")
    print("Falling back to in-memory storage")
    # For demo purposes, we'll use a simple in-memory storage if MongoDB is not available
    client = None
    todos_collection = None
    users_collection = None

# In-memory storage as fallback
todos_memory = []
users_memory = []
todo_counter = 1
user_counter = 1

def serialize_doc(doc):
    """Convert MongoDB document to JSON-serializable format"""
    if not doc:
        return None
    # Create a copy to avoid mutating the original
    doc_copy = dict(doc)
    if '_id' in doc_copy:
        doc_copy['_id'] = str(doc_copy['_id'])
    if 'created_at' in doc_copy and isinstance(doc_copy['created_at'], datetime):
        doc_copy['created_at'] = doc_copy['created_at'].isoformat()
    if 'updated_at' in doc_copy and isinstance(doc_copy['updated_at'], datetime):
        doc_copy['updated_at'] = doc_copy['updated_at'].isoformat()
    return doc_copy

def get_todos():
    """Get all todos from database or memory"""
    if todos_collection is not None:
        try:
            todos = list(todos_collection.find().sort("created_at", -1))
            return [serialize_doc(todo.copy()) for todo in todos]
        except Exception as e:
            print(f"Error fetching todos from DB: {e}")
    return [serialize_doc(todo.copy()) for todo in todos_memory]

def save_todo(todo_data):
    """Save todo to database or memory"""
    global todo_counter
    if todos_collection is not None:
        try:
            result = todos_collection.insert_one(todo_data.copy())
            todo_data['_id'] = str(result.inserted_id)
            return serialize_doc(todo_data.copy())
        except Exception as e:
            print(f"Error saving todo to DB: {e}")
    
    # Fallback to memory
    todo_data['_id'] = str(todo_counter)
    todo_counter += 1
    todos_memory.append(todo_data.copy())
    return serialize_doc(todo_data.copy())

def update_todo(todo_id, update_data):
    """Update todo in database or memory"""
    if todos_collection is not None:
        try:
            todos_collection.update_one(
                {"_id": ObjectId(todo_id)},
                {"$set": update_data}
            )
            return True
        except:
            pass
    
    # Fallback to memory
    for todo in todos_memory:
        if todo['_id'] == todo_id:
            todo.update(update_data)
            return True
    return False

def delete_todo(todo_id):
    """Delete todo from database or memory"""
    if todos_collection is not None:
        try:
            result = todos_collection.delete_one({"_id": ObjectId(todo_id)})
            return result.deleted_count > 0
        except:
            pass
    
    # Fallback to memory
    for i, todo in enumerate(todos_memory):
        if todo['_id'] == todo_id:
            todos_memory.pop(i)
            return True
    return False

def create_user(user_data):
    """Create a new user"""
    global user_counter
    if users_collection is not None:
        try:
            # Store in database
            result = users_collection.insert_one(user_data.copy())
            # Create response with serialized data
            response_data = user_data.copy()
            response_data['_id'] = result.inserted_id
            return serialize_doc(response_data)
        except Exception as e:
            print(f"Error creating user in DB: {e}")
    
    # Fallback to memory
    memory_user = user_data.copy()
    memory_user['_id'] = str(user_counter)
    user_counter += 1
    users_memory.append(memory_user)  # Store original with datetime
    return serialize_doc(memory_user.copy())  # Serialize a copy for response

def get_user_by_email(email):
    """Find user by email"""
    if users_collection is not None:
        try:
            user = users_collection.find_one({"email": email})
            if user:
                return serialize_doc(user)
        except Exception as e:
            print(f"Error finding user in DB: {e}")
            
    for user in users_memory:
        if user.get('email') == email:
            return user.copy()  # Return copy of original data (not serialized)
    return None

@app.route('/')
def index():
    """Render the main todo list page"""
    return render_template('index.html')

@app.route('/api/todos', methods=['GET'])
def get_todos_api():
    """Get all todos"""
    try:
        todos = get_todos()
        return jsonify({
            'success': True,
            'todos': todos,
            'count': len(todos)
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/todos', methods=['POST'])
def create_todo():
    """Create a new todo"""
    try:
        data = request.get_json()
        
        if not data or 'title' not in data:
            return jsonify({
                'success': False,
                'error': 'Title is required'
            }), 400
        
        todo_data = {
            'title': data['title'].strip(),
            'description': data.get('description', '').strip(),
            'completed': False,
            'priority': data.get('priority', 'medium'),
            'category': data.get('category', 'general'),
            'due_date': data.get('due_date'),
            'user_id': data.get('user_id'), # Link todo to user
            'created_at': datetime.utcnow(),
            'updated_at': datetime.utcnow()
        }
        
        todo = save_todo(todo_data)
        
        return jsonify({
            'success': True,
            'todo': todo,
            'message': 'Todo created successfully'
        }), 201
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/todos/<todo_id>', methods=['PUT'])
def update_todo_api(todo_id):
    """Update an existing todo"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        update_data = {
            'updated_at': datetime.utcnow()
        }
        
        # Update allowed fields
        allowed_fields = ['title', 'description', 'completed', 'priority', 'category', 'due_date']
        for field in allowed_fields:
            if field in data:
                update_data[field] = data[field]
        
        success = update_todo(todo_id, update_data)
        
        if success:
            return jsonify({
                'success': True,
                'message': 'Todo updated successfully'
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Todo not found'
            }), 404
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/todos/<todo_id>', methods=['DELETE'])
def delete_todo_api(todo_id):
    """Delete a todo"""
    try:
        success = delete_todo(todo_id)
        
        if success:
            return jsonify({
                'success': True,
                'message': 'Todo deleted successfully'
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Todo not found'
            }), 404
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/todos/bulk-delete', methods=['POST'])
def bulk_delete_todos():
    """Delete multiple todos"""
    try:
        data = request.get_json()
        todo_ids = data.get('todo_ids', [])
        
        deleted_count = 0
        for todo_id in todo_ids:
            if delete_todo(todo_id):
                deleted_count += 1
        
        return jsonify({
            'success': True,
            'message': f'{deleted_count} todos deleted successfully',
            'deleted_count': deleted_count
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get todo statistics"""
    try:
        todos = get_todos()
        
        total = len(todos)
        completed = len([t for t in todos if t.get('completed', False)])
        pending = total - completed
        
        # Priority breakdown
        priority_stats = {'high': 0, 'medium': 0, 'low': 0}
        for todo in todos:
            priority = todo.get('priority', 'medium')
            if priority in priority_stats:
                priority_stats[priority] += 1
        
        # Category breakdown
        category_stats = {}
        for todo in todos:
            category = todo.get('category', 'general')
            category_stats[category] = category_stats.get(category, 0) + 1
        
        return jsonify({
            'success': True,
            'stats': {
                'total': total,
                'completed': completed,
                'pending': pending,
                'completion_rate': round((completed / total * 100) if total > 0 else 0, 1),
                'priority_breakdown': priority_stats,
                'category_breakdown': category_stats
            }
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/users/register', methods=['POST'])
def register_user():
    """Register a new user"""
    try:
        data = request.get_json()
        if not data or 'email' not in data or 'password' not in data:
            return jsonify({'success': False, 'error': 'Email and password required'}), 400
        
        email = data['email']
        password = data['password']
        name = data.get('name', 'User')
        
        print(f"Registration attempt for: {email}")
        
        if get_user_by_email(email):
            print(f"User already exists: {email}")
            return jsonify({'success': False, 'error': 'User already exists'}), 400
            
        user_data = {
            'email': email,
            'password': password,
            'name': name,
            'created_at': datetime.utcnow()
        }
        
        print(f"Creating user with email: {email}, password: {password}")
        user = create_user(user_data)
        print(f"User created successfully: {user.get('_id')}")
        
        return jsonify({'success': True, 'user': user}), 201
    except Exception as e:
        print(f"Error in register_user: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/users/login', methods=['POST'])
def login_user():
    """Login user"""
    try:
        data = request.get_json()
        email = data.get('email')
        password = data.get('password')
        
        print(f"Login attempt for: {email}")
        user = get_user_by_email(email)
        
        if user:
            print(f"User found: {email}")
            print(f"Stored password: {user.get('password')}")
            print(f"Provided password: {password}")
            print(f"Match: {user['password'] == password}")
            
            if user['password'] == password:
                return jsonify({'success': True, 'user': user})
            else:
                return jsonify({'success': False, 'error': 'Invalid password'}), 401
        else:
            print(f"User not found: {email}")
            return jsonify({'success': False, 'error': 'User not found'}), 401
            
    except Exception as e:
        print(f"Error in login_user: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/analytics/user/<user_id>', methods=['GET'])
def get_user_analytics(user_id):
    """Get detailed analytics for a specific user using MongoDB Aggregation"""
    try:
        if todos_collection is not None:
            # MongoDB Aggregation Pipeline
            pipeline = [
                {"$match": {"user_id": user_id}},
                {"$facet": {
                    "summary": [
                        {"$group": {
                            "_id": None,
                            "total": {"$sum": 1},
                            "completed": {"$sum": {"$cond": [{"$eq": ["$completed", True]}, 1, 0]}},
                            "pending": {"$sum": {"$cond": [{"$eq": ["$completed", False]}, 1, 0]}}
                        }}
                    ],
                    "trend": [
                        {"$match": {
                            "completed": True,
                            "updated_at": {"$gte": datetime.utcnow() - timedelta(days=7)}
                        }},
                        {"$group": {
                            "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$updated_at"}},
                            "count": {"$sum": 1}
                        }},
                        {"$sort": {"_id": 1}}
                    ],
                    "priority_breakdown": [
                        {"$group": {"_id": "$priority", "count": {"$sum": 1}}}
                    ]
                }}
            ]
            
            result = list(todos_collection.aggregate(pipeline))[0]
            
            summary = result['summary'][0] if result['summary'] else {'total': 0, 'completed': 0, 'pending': 0}
            
            # Process trend data
            trend_data = {item['_id']: item['count'] for item in result['trend']}
            
            # Fill in missing days for the last 7 days
            today = datetime.utcnow().date()
            final_trend = {}
            for i in range(7):
                date_key = (today - timedelta(days=i)).strftime('%Y-%m-%d')
                final_trend[date_key] = trend_data.get(date_key, 0)

            return jsonify({
                'success': True,
                'analytics': {
                    'user_id': user_id,
                    'total_tasks': summary.get('total', 0),
                    'completed_tasks': summary.get('completed', 0),
                    'pending_tasks': summary.get('pending', 0),
                    'completion_rate': round((summary.get('completed', 0) / summary.get('total', 1) * 100) if summary.get('total', 0) > 0 else 0, 1),
                    'weekly_trend': final_trend,
                    'priority_breakdown': result.get('priority_breakdown', [])
                }
            })
            
        else:
            # Fallback for in-memory storage (keep existing logic)
            all_todos = get_todos()
            user_todos = [t for t in all_todos if t.get('user_id') == user_id]
            
            total = len(user_todos)
            completed = len([t for t in user_todos if t.get('completed', False)])
            pending = total - completed
            
            today = datetime.utcnow().date()
            trend = {}
            for i in range(7):
                date_key = (today - timedelta(days=i)).strftime('%Y-%m-%d')
                trend[date_key] = 0
                
            for todo in user_todos:
                if todo.get('completed') and todo.get('updated_at'):
                    updated_at = todo['updated_at']
                    if isinstance(updated_at, str):
                        try:
                            updated_at = datetime.fromisoformat(updated_at.replace('Z', '+00:00'))
                        except:
                            continue
                    date_key = updated_at.date().strftime('%Y-%m-%d')
                    if date_key in trend:
                        trend[date_key] += 1

            return jsonify({
                'success': True,
                'analytics': {
                    'user_id': user_id,
                    'total_tasks': total,
                    'completed_tasks': completed,
                    'pending_tasks': pending,
                    'completion_rate': round((completed / total * 100) if total > 0 else 0, 1),
                    'weekly_trend': trend
                }
            })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    os.makedirs('templates', exist_ok=True)
    
    print("Todo List Application Starting...")
    print("Features included:")
    print("- CRUD operations for todos")
    print("- Priority levels (high, medium, low)")
    print("- Categories")
    print("- Due dates")
    print("- Bulk operations")
    print("- Statistics dashboard")
    print("- MongoDB integration with memory fallback")
    print("\nApplication will be available at:")
    print("- Local: http://localhost:3000")
    print("- Network: http://192.168.29.70:3000")
    
    app.run(debug=True, host='0.0.0.0', port=3000)