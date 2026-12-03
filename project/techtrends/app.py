
import sqlite3
import logging
import threading
import sys

from flask import (
    Flask, jsonify, json, render_template,
    request, url_for, redirect, flash
)


# ==========================================
# 1. Configure logging
# ==========================================

formatter = logging.Formatter(
    '%(asctime)s %(levelname)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)


# STDOUT Handler: DEBUG / INFO / WARNING
class MaxLevelFilter(logging.Filter):
    def __init__(self, max_level):
        super().__init__()
        self.max_level = max_level

    def filter(self, record):
        return record.levelno < self.max_level


stdout_handler = logging.StreamHandler(sys.stdout)
stdout_handler.setLevel(logging.DEBUG)
stdout_handler.addFilter(MaxLevelFilter(logging.ERROR))
stdout_handler.setFormatter(formatter)


# STDERR Handler: ERROR and above
stderr_handler = logging.StreamHandler(sys.stderr)
stderr_handler.setLevel(logging.ERROR)
stderr_handler.setFormatter(formatter)


# ==========================================
# 2. Database connection counter
# ==========================================

db_connection_count = 0
db_connection_lock = threading.Lock()


def get_db_connection():
    global db_connection_count

    connection = sqlite3.connect('database.db')
    connection.row_factory = sqlite3.Row

    with db_connection_lock:
        db_connection_count += 1

    return connection


# ==========================================
# 3. Flask application
# ==========================================

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your secret key'

# Configure Flask logger
app.logger.setLevel(logging.DEBUG)
app.logger.handlers.clear()
app.logger.addHandler(stdout_handler)
app.logger.addHandler(stderr_handler)
app.logger.propagate = False


# Configure Werkzeug access logger
werkzeug_logger = logging.getLogger('werkzeug')
werkzeug_logger.setLevel(logging.INFO)
werkzeug_logger.handlers.clear()
werkzeug_logger.addHandler(stdout_handler)
werkzeug_logger.propagate = False


# ==========================================
# 4. Database functions
# ==========================================

def get_post(post_id):
    connection = get_db_connection()

    try:
        post = connection.execute(
            'SELECT * FROM posts WHERE id = ?',
            (post_id,)
        ).fetchone()

        return post

    finally:
        connection.close()


# ==========================================
# 5. Application routes
# ==========================================

@app.route('/')
def index():
    connection = get_db_connection()

    try:
        posts = connection.execute(
            'SELECT * FROM posts'
        ).fetchall()

    finally:
        connection.close()

    app.logger.debug('Index page accessed')

    return render_template('index.html', posts=posts)


# Access an article
@app.route('/<int:post_id>')
def post(post_id):
    post = get_post(post_id)

    if post is None:
        # Log 404 errors to STDERR
        app.logger.error(
            '404 Not Found: Article with ID %s does not exist',
            post_id
        )

        return render_template('404.html'), 404

    # Log successful article access to STDOUT
    app.logger.info(
        'Article accessed: ID %s, title: %s',
        post_id,
        post['title']
    )

    return render_template('post.html', post=post)


# Access About Us page
@app.route('/about')
def about():
    app.logger.info('About Us page accessed')

    return render_template('about.html')


# Create a new article
@app.route('/create', methods=('GET', 'POST'))
def create():

    if request.method == 'POST':

        title = request.form['title']
        content = request.form['content']

        if not title:
            flash('Title is required!')

            app.logger.warning(
                'Article creation failed: title is required'
            )

        else:
            connection = get_db_connection()

            try:
                connection.execute(
                    'INSERT INTO posts (title, content) VALUES (?, ?)',
                    (title, content)
                )

                connection.commit()

            finally:
                connection.close()

            # Log successful article creation to STDOUT
            app.logger.info(
                'New article created: %s',
                title
            )

            return redirect(url_for('index'))

    app.logger.debug('Create article page accessed')

    return render_template('create.html')


# Health check
@app.route('/healthz')
def healthz():

    response = app.response_class(
        response=json.dumps({"result": "OK - healthy"}),
        status=200,
        mimetype='application/json'
    )

    app.logger.info('Health check successful')
    app.logger.debug('Health check DEBUG message')

    return response


# Metrics
@app.route('/metrics')
def metrics():

    connection = get_db_connection()

    try:
        post_count = connection.execute(
            'SELECT COUNT(*) FROM posts'
        ).fetchone()[0]

    finally:
        connection.close()

    with db_connection_lock:
        total_connections = db_connection_count

    response = {
        "status": "success",
        "code": 0,
        "data": {
            "db_connection_count": total_connections,
            "post_count": post_count
        }
    }

    app.logger.info('Metrics request successful')

    return jsonify(response), 200


# ==========================================
# 6. Start application
# ==========================================

if __name__ == "__main__":
    app.logger.info('TechTrends application starting')

    app.run(
        host='0.0.0.0',
        port=3111
    )
