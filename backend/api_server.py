"""
Flask API Server for AI Diet and Workout Recommendation System
VS Code optimized version with proper error handling, logging, and configuration
"""

from flask import Flask, request, jsonify, session
from flask_cors import CORS
import psycopg2
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
import logging

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).parent.parent))

# Import our modules
from backend.ml_models import DietRecommendationSystem, WorkoutRecommendationSystem, CalorieBurnPredictor
from backend.database_setup import DatabaseManager
from backend.config import get_config

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def create_app(config=None):
    """Application factory pattern"""
    app = Flask(__name__)
    
    # Load configuration
    if config is None:
        config = get_config()
    
    app.config.from_object(config)
    config.init_app(app)
    
    # Setup CORS
    CORS(app, supports_credentials=True, origins=config.CORS_ORIGINS)
    
    # Initialize systems
    db = DatabaseManager(config)
    diet_system = DietRecommendationSystem(config)
    workout_system = WorkoutRecommendationSystem(config)
    calorie_predictor = CalorieBurnPredictor(config)
    
    # Try to load trained models
    try:
        diet_system.load_models()
        calorie_predictor.load_model()
        logger.info("✅ ML models loaded successfully!")
    except Exception as e:
        logger.warning(f"⚠️ ML models not found: {e}")
        logger.info("Please run 'python backend/ml_models.py' first to train the models.")
    
    # Routes
    @app.route('/api/health', methods=['GET'])
    def health_check():
        """Health check endpoint"""
        return jsonify({
            'success': True,
            'message': 'AI Diet & Workout API is running',
            'timestamp': datetime.now().isoformat(),
            'version': '1.0.0'
        })
    
    @app.route('/api/register', methods=['POST'])
    def register():
        """Register a new user"""
        try:
            data = request.get_json()
            
            if not data or not all(k in data for k in ['email', 'password', 'name']):
                return jsonify({
                    'success': False,
                    'message': 'Missing required fields: email, password, name'
                }), 400
            
            user_id = db.create_user(
                email=data['email'],
                password=data['password'],
                name=data['name']
            )
            
            if user_id:
                session['user_id'] = user_id
                logger.info(f"New user registered: {data['email']}")
                return jsonify({
                    'success': True,
                    'message': 'User registered successfully',
                    'user': {
                        'id': user_id,
                        'email': data['email'],
                        'name': data['name']
                    }
                })
            else:
                return jsonify({
                    'success': False,
                    'message': 'Email already exists'
                }), 400
                
        except Exception as e:
            logger.error(f"Registration error: {e}")
            return jsonify({
                'success': False,
                'message': f'Registration failed: {str(e)}'
            }), 500

    @app.route('/api/login', methods=['POST'])
    def login():
        """Authenticate user login"""
        try:
            data = request.get_json()
            
            if not data or not all(k in data for k in ['email', 'password']):
                return jsonify({
                    'success': False,
                    'message': 'Missing email or password'
                }), 400
            
            user = db.authenticate_user(data['email'], data['password'])
            
            if user:
                session['user_id'] = user['id']
                
                # Check if user has completed profile
                profile = db.get_user_profile(user['id'])
                
                logger.info(f"User logged in: {data['email']}")
                return jsonify({
                    'success': True,
                    'message': 'Login successful',
                    'user': {
                        'id': user['id'],
                        'email': user['email'],
                        'name': user['name'],
                        'profile_complete': profile is not None
                    }
                })
            else:
                return jsonify({
                    'success': False,
                    'message': 'Invalid email or password'
                }), 401
                
        except Exception as e:
            logger.error(f"Login error: {e}")
            return jsonify({
                'success': False,
                'message': f'Login failed: {str(e)}'
            }), 500

    @app.route('/api/logout', methods=['POST'])
    def logout():
        """Logout user"""
        session.pop('user_id', None)
        return jsonify({'success': True, 'message': 'Logged out successfully'})

    @app.route('/api/profile', methods=['POST'])
    def save_profile():
        """Save user profile and generate recommendations"""
        if 'user_id' not in session:
            return jsonify({'success': False, 'message': 'Not authenticated'}), 401
        
        try:
            data = request.get_json()
            user_id = session['user_id']
            
            if not data:
                return jsonify({
                    'success': False,
                    'message': 'No profile data provided'
                }), 400
            
            # Validate required fields
            required_fields = ['age', 'gender', 'height', 'weight', 'goal', 
                             'diet_preference', 'activity_level', 'workout_time']
            
            if not all(field in data for field in required_fields):
                return jsonify({
                    'success': False,
                    'message': f'Missing required fields: {required_fields}'
                }), 400
            
            # Save profile to database
            db.save_user_profile(user_id, data)
            
            # Generate diet plan
            diet_plan = diet_system.predict_diet_plan(data)
            
            # Generate workout plan
            workout_plan = workout_system.generate_workout_plan(data)
            
            # Save plans to database
            today = datetime.now().strftime('%Y-%m-%d')
            db.save_diet_plan(user_id, today, diet_plan['meal_plan'])
            db.save_workout_plan(user_id, today, workout_plan)
            
            logger.info(f"Profile saved and plans generated for user {user_id}")
            return jsonify({
                'success': True,
                'message': 'Profile saved and plans generated',
                'diet_plan': diet_plan,
                'workout_plan': workout_plan
            })
            
        except Exception as e:
            logger.error(f"Profile save error: {e}")
            return jsonify({
                'success': False,
                'message': f'Failed to save profile: {str(e)}'
            }), 500

    @app.route('/api/diet-plan', methods=['GET'])
    def get_diet_plan():
        """Get current diet plan"""
        if 'user_id' not in session:
            return jsonify({'success': False, 'message': 'Not authenticated'}), 401
        
        try:
            user_id = session['user_id']
            date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
            conn = psycopg2.connect(db.db_url)
            cursor = conn.cursor()
            cursor.execute('''
                SELECT meal_type, food_item, calories, protein, carbs, fat
                FROM diet_plans 
                WHERE user_id = %s AND date = %s
                ORDER BY meal_type, id
            ''', (user_id, date))
            results = cursor.fetchall()
            conn.close()
            # Organize by meal type
            meals = {}
            total_calories = 0
            total_protein = 0
            total_carbs = 0
            total_fat = 0
            for row in results:
                meal_type, food_item, calories, protein, carbs, fat = row
                if meal_type not in meals:
                    meals[meal_type] = []
                meals[meal_type].append({
                    'name': food_item,
                    'calories': calories,
                    'protein': protein,
                    'carbs': carbs,
                    'fat': fat
                })
                total_calories += calories
                total_protein += protein
                total_carbs += carbs
                total_fat += fat
            return jsonify({
                'success': True,
                'meals': meals,
                'totals': {
                    'calories': total_calories,
                    'protein': total_protein,
                    'carbs': total_carbs,
                    'fat': total_fat
                }
            })
        except Exception as e:
            logger.error(f"Diet plan retrieval error: {e}")
            return jsonify({
                'success': False,
                'message': f'Failed to get diet plan: {str(e)}'
            }), 500

    @app.route('/api/workout-plan', methods=['GET'])
    def get_workout_plan():
        """Get current workout plan"""
        if 'user_id' not in session:
            return jsonify({'success': False, 'message': 'Not authenticated'}), 401
        
        try:
            user_id = session['user_id']
            date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
            conn = psycopg2.connect(db.db_url)
            cursor = conn.cursor()
            cursor.execute('''
                SELECT workout_name, exercise_name, sets, reps, duration, calories_burned, completed
                FROM workout_plans 
                WHERE user_id = %s AND date = %s
                ORDER BY id
            ''', (user_id, date))
            results = cursor.fetchall()
            conn.close()
            if not results:
                return jsonify({'success': False, 'message': 'No workout plan found'})
            workout_name = results[0][0]
            exercises = []
            total_duration = 0
            total_calories = 0
            for row in results:
                _, exercise_name, sets, reps, duration, calories_burned, completed = row
                exercises.append({
                    'name': exercise_name,
                    'sets': sets,
                    'reps': reps,
                    'duration': duration,
                    'calories': calories_burned,
                    'completed': bool(completed)
                })
                total_duration += duration or 0
                total_calories += calories_burned or 0
            return jsonify({
                'success': True,
                'workout': {
                    'name': workout_name,
                    'exercises': exercises,
                    'total_duration': total_duration,
                    'total_calories': total_calories
                }
            })
        except Exception as e:
            logger.error(f"Workout plan retrieval error: {e}")
            return jsonify({
                'success': False,
                'message': f'Failed to get workout plan: {str(e)}'
            }), 500

    @app.route('/api/log-progress', methods=['POST'])
    def log_progress():
        """Log daily progress"""
        if 'user_id' not in session:
            return jsonify({'success': False, 'message': 'Not authenticated'}), 401
        
        try:
            data = request.get_json()
            user_id = session['user_id']
            
            db.log_daily_progress(
                user_id=user_id,
                date=data.get('date', datetime.now().strftime('%Y-%m-%d')),
                weight=data.get('weight'),
                calories_consumed=data.get('calories_consumed'),
                calories_burned=data.get('calories_burned'),
                workouts_completed=data.get('workouts_completed'),
                notes=data.get('notes')
            )
            
            return jsonify({
                'success': True,
                'message': 'Progress logged successfully'
            })
            
        except Exception as e:
            logger.error(f"Progress logging error: {e}")
            return jsonify({
                'success': False,
                'message': f'Failed to log progress: {str(e)}'
            }), 500

    @app.route('/api/progress-data', methods=['GET'])
    def get_progress_data():
        """Get user progress data"""
        if 'user_id' not in session:
            return jsonify({'success': False, 'message': 'Not authenticated'}), 401
        
        try:
            user_id = session['user_id']
            days = int(request.args.get('days', 30))
            
            df = db.get_progress_data(user_id, days)
            
            # Convert DataFrame to JSON-serializable format
            progress_data = {
                'dates': df['date'].tolist(),
                'weights': df['weight'].fillna(0).tolist(),
                'calories_consumed': df['calories_consumed'].fillna(0).tolist(),
                'calories_burned': df['calories_burned'].fillna(0).tolist(),
                'workouts_completed': df['workouts_completed'].fillna(0).tolist()
            }
            
            return jsonify({
                'success': True,
                'data': progress_data
            })
            
        except Exception as e:
            logger.error(f"Progress data retrieval error: {e}")
            return jsonify({
                'success': False,
                'message': f'Failed to get progress data: {str(e)}'
            }), 500

    @app.route('/api/predict-calories', methods=['POST'])
    def predict_calories():
        """Predict calories burned for a workout"""
        if 'user_id' not in session:
            return jsonify({'success': False, 'message': 'Not authenticated'}), 401
        
        try:
            data = request.get_json()
            user_id = session['user_id']
            
            if not data or not all(k in data for k in ['workout_type', 'intensity', 'duration']):
                return jsonify({
                    'success': False,
                    'message': 'Missing required fields: workout_type, intensity, duration'
                }), 400
            
            # Get user profile
            profile = db.get_user_profile(user_id)
            if not profile:
                return jsonify({'success': False, 'message': 'User profile not found'}), 404
            
            # Predict calories
            predicted_calories = calorie_predictor.predict_calories(
                user_data={
                    'age': profile['age'],
                    'weight': profile['weight'],
                    'gender': profile['gender']
                },
                workout_data={
                    'type': data['workout_type'],
                    'intensity': data['intensity'],
                    'duration': data['duration']
                }
            )
            
            return jsonify({
                'success': True,
                'predicted_calories': predicted_calories
            })
            
        except Exception as e:
            logger.error(f"Calorie prediction error: {e}")
            return jsonify({
                'success': False,
                'message': f'Failed to predict calories: {str(e)}'
            }), 500

    @app.route('/api/dashboard-stats', methods=['GET'])
    def get_dashboard_stats():
        """Get dashboard statistics"""
        if 'user_id' not in session:
            return jsonify({'success': False, 'message': 'Not authenticated'}), 401
        
        try:
            user_id = session['user_id']
            # Get today's data
            today = datetime.now().strftime('%Y-%m-%d')
            conn = psycopg2.connect(db.db_url)
            cursor = conn.cursor()
            # Get today's diet plan calories
            cursor.execute('''
                SELECT SUM(calories) FROM diet_plans 
                WHERE user_id = %s AND date = %s
            ''', (user_id, today))
            result = cursor.fetchone()
            calories_planned = result[0] if result and result[0] else 0
            # Get today's workout calories
            cursor.execute('''
                SELECT SUM(calories_burned) FROM workout_plans 
                WHERE user_id = %s AND date = %s
            ''', (user_id, today))
            result = cursor.fetchone()
            calories_workout = result[0] if result and result[0] else 0
            # Get today's progress log
            cursor.execute('''
                SELECT calories_consumed, calories_burned, workouts_completed 
                FROM daily_logs 
                WHERE user_id = %s AND date = %s
            ''', (user_id, today))
            log_data = cursor.fetchone()
            # Get user profile for target calories
            profile = db.get_user_profile(user_id)
            target_calories = profile['target_calories'] if profile else 2000
            conn.close()
            stats = {
                'calories_target': target_calories,
                'calories_planned': calories_planned,
                'calories_consumed': log_data[0] if log_data and log_data[0] else 0,
                'calories_burned': log_data[1] if log_data and log_data[1] else calories_workout,
                'workouts_completed': log_data[2] if log_data and log_data[2] else 0,
                'workouts_planned': 1 if calories_workout > 0 else 0
            }
            return jsonify({
                'success': True,
                'stats': stats
            })
        except Exception as e:
            logger.error(f"Dashboard stats error: {e}")
            return jsonify({
                'success': False,
                'message': f'Failed to get dashboard stats: {str(e)}'
            }), 500

    @app.route('/api/complete-exercise', methods=['POST'])
    def complete_exercise():
        """Mark an exercise as completed"""
        if 'user_id' not in session:
            return jsonify({'success': False, 'message': 'Not authenticated'}), 401
        
        try:
            data = request.get_json()
            user_id = session['user_id']
            if not data or not all(k in data for k in ['date', 'exercise_name']):
                return jsonify({
                    'success': False,
                    'message': 'Missing required fields: date, exercise_name'
                }), 400
            conn = psycopg2.connect(db.db_url)
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE workout_plans SET completed = TRUE
                WHERE user_id = %s AND date = %s AND exercise_name = %s
            ''', (user_id, data['date'], data['exercise_name']))
            conn.commit()
            conn.close()
            return jsonify({
                'success': True,
                'message': 'Exercise marked as completed'
            })
        except Exception as e:
            logger.error(f"Exercise completion error: {e}")
            return jsonify({
                'success': False,
                'message': f'Failed to complete exercise: {str(e)}'
            }), 500

    return app

def main():
    """Main function to run the Flask server"""
    print("=== AI Diet & Workout API Server ===")
    print("VS Code Optimized Version")
    print("Starting Flask server...")
    
    # Get configuration
    config = get_config()
    
    # Create app
    app = create_app(config)
    
    print(f"API will be available at: http://{config.API_HOST}:{config.API_PORT}")
    print("\nAvailable endpoints:")
    print("- GET  /api/health - Health check")
    print("- POST /api/register - Register new user")
    print("- POST /api/login - User login")
    print("- POST /api/logout - User logout")
    print("- POST /api/profile - Save user profile")
    print("- GET  /api/diet-plan - Get diet plan")
    print("- GET  /api/workout-plan - Get workout plan")
    print("- POST /api/log-progress - Log daily progress")
    print("- GET  /api/progress-data - Get progress data")
    print("- POST /api/predict-calories - Predict calorie burn")
    print("- GET  /api/dashboard-stats - Get dashboard statistics")
    print("- POST /api/complete-exercise - Mark exercise complete")
    
    print("\n🎮 Demo user credentials:")
    print("Email: demo@example.com")
    print("Password: password123")
    
    print("\n🐛 VS Code Integration:")
    print("- Use F5 to start debugging")
    print("- Set breakpoints in the code")
    print("- Use integrated terminal for testing")
    
    # Run the app
    try:
        app.run(
            host=config.API_HOST,
            port=config.API_PORT,
            debug=config.DEBUG
        )
    except KeyboardInterrupt:
        print("\n👋 Server stopped by user. Goodbye!")
    except Exception as e:
        logger.error(f"Server error: {e}")
        print(f"❌ Server failed to start: {e}")

if __name__ == '__main__':
    main()
