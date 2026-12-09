from flask import Flask, redirect, url_for
from versions.v0_1.routes import app as v0_1
from versions.v0_1_1.routes import app as v0_1_1
from versions.v0_1_2.routes import app as v0_1_2
from versions.v0_1_3.routes import app as v0_1_3

from versions.v2.routes import app as v2

app = Flask(__name__)

# ✅ Register versioned routes
app.register_blueprint(v0_1, url_prefix="/v0.1")
app.register_blueprint(v0_1_1, url_prefix="/v0.1.1")
app.register_blueprint(v0_1_2, url_prefix="/v0.1.2")
app.register_blueprint(v0_1_3, url_prefix="/v0.1.3")
app.register_blueprint(v2, url_prefix="/v2")

@app.route("/")
def index():
    return redirect(url_for("protoslice_v2.home"))

@app.errorhandler(404)
def page_not_found(e):
    return "API version not found! Check for API version.", 404

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5252)
