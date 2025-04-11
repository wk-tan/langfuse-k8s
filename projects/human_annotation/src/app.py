import dash_bootstrap_components as dbc
import layout
from callbacks import register_callbacks
from dash import Dash
from server import server

external_stylesheets = [dbc.themes.BOOTSTRAP]


app = Dash(
    __name__,
    routes_pathname_prefix="/dashboard/",
    server=server,
    external_stylesheets=external_stylesheets,
)
app.layout = layout.layout
app = register_callbacks(app)

if __name__ == "__main__":
    app.run_server(debug=True, host="0.0.0.0", port=8080)
