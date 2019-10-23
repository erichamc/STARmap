import datajoint as dj
import flask

app = flask.Flask(__name__)

schema = dj.schema('dev_stitching')
schema.spawn_missing_classes()

@app.route("/")
def hello():
    return "Hello World from Flask in a uWSGI Nginx Docker container with \
     Python 3.6 (from the example template)"

@app.route('/pipeline/diagram')
def pipeline_diagram():
    diagram = dj.ERD(schema)
    svg = diagram.make_dot().create_svg()
    return flask.render_template('pipeline_diagram.html', svg=flask.Markup(svg))

if __name__ == '__main__':
    # Only for debugging while developing
    app.run(host='0.0.0.0', debug=True, port=80)
