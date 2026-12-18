@app.route("/")
@login
def index():
    data = load()
    return data
