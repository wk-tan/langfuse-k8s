import dash_bootstrap_components as dbc
from dash import dash_table, dcc, html

layout = html.Div(
    [
        dcc.Store(id="full-table-data"),
        dcc.Store(id="experiment-prompt-mapping"),
        dbc.Modal(
            [
                dbc.ModalHeader(dbc.ModalTitle("Full Text")),
                dbc.ModalBody(id="modal-content"),
            ],
            id="modal",
            size="lg",
            is_open=False,
        ),
        html.Div(
            [
                html.H1("Human Annotation App", style={"margin": "0"}),
                html.Button(
                    "Refresh Metadata",
                    id="refresh-metadata",
                    n_clicks=0,
                    style={
                        "backgroundColor": "gray",
                        "color": "white",
                        "fontSize": "14px",
                        "padding": "5px 10px",
                        "marginLeft": "auto",
                    },
                ),
                html.Span(id="refresh-status", style={"marginLeft": "10px"}),
            ],
            style={
                "display": "flex",
                "alignItems": "center",
                "justifyContent": "space-between",
            },
        ),
        # Filter Row (Experiment & Prompt)
        html.Div(
            [
                html.Div(
                    [
                        html.Label("Experiment Filter", style={"fontWeight": "bold"}),
                        dcc.Dropdown(
                            id="experiment-filter",
                            placeholder="Select Experiment",
                            style={"width": "100%"},
                        ),
                    ],
                    style={"width": "45%"},
                ),
                html.Div(
                    [
                        html.Label("Prompt Filter", style={"fontWeight": "bold"}),
                        dcc.Dropdown(
                            id="prompt-filter",
                            placeholder="Select Prompt",
                            style={"width": "100%"},
                        ),
                    ],
                    style={"width": "45%"},
                ),
                html.Button(
                    "Fetch Data",
                    id="fetch-data",
                    n_clicks=0,
                    style={
                        "backgroundColor": "blue",
                        "color": "white",
                        "fontSize": "14px",
                        "padding": "5px 10px",
                    },
                ),
            ],
            style={
                "display": "flex",
                "gap": "10px",
                "alignItems": "center",
                "marginTop": "10px",
            },
        ),
        # Annotation Filter on New Line
        html.Div(
            [
                html.Label("Annotation Status", style={"fontWeight": "bold"}),
                dcc.Dropdown(
                    id="annotated-filter",
                    options=[
                        {"label": "Yes", "value": "yes"},
                        {"label": "No", "value": "no"},
                    ],
                    value="no",
                    placeholder="Annotated?",
                    style={"width": "30%"},
                ),
            ],
            style={"marginTop": "10px"},
        ),
        html.Div(
            [
                html.Div(
                    id="total-rows",
                    style={
                        "border": "1px solid black",
                        "padding": "10px",
                        "textAlign": "center",
                        "width": "30%",
                    },
                ),
                html.Div(
                    id="total-test-cases",
                    style={
                        "border": "1px solid black",
                        "padding": "10px",
                        "textAlign": "center",
                        "width": "30%",
                    },
                ),
                html.Div(
                    id="annotated-status",
                    style={
                        "border": "1px solid black",
                        "padding": "10px",
                        "textAlign": "center",
                        "width": "30%",
                    },
                ),
            ],
            style={
                "display": "flex",
                "gap": "10px",
                "marginTop": "20px",
                "marginBottom": "20px",
            },
        ),
        html.H4("Prompt Output for Evaluation", style={"marginBottom": "10px"}),
        dash_table.DataTable(
            id="annotation-table",
            columns=[
                {"name": "Id", "id": "index", "editable": False},
                {
                    "name": "Prompt",
                    "id": "short_input_text",
                    "editable": False,
                },
                {
                    "name": "Output",
                    "id": "short_output_text",
                    "editable": False,
                    "presentation": "markdown",
                },
                {
                    "name": "Status",
                    "id": "metric_status",
                    "presentation": "dropdown",
                },
                {"name": "Score", "id": "metric_score", "presentation": "dropdown"},
                {
                    "name": "Comment(Optional)",
                    "id": "metric_comment",
                    "editable": True,
                },
            ],
            style_cell_conditional=[
                {"if": {"column_id": "index"}, "width": "5%"},
                {
                    "if": {"column_id": "short_input_text"},
                    "width": "35%",
                    "whiteSpace": "normal",
                    "overflow": "hidden",
                    "textAlign": "left",
                    "cursor": "pointer",
                },
                {
                    "if": {"column_id": "short_output_text"},
                    "width": "35%",
                    "whiteSpace": "normal",
                    "overflow": "hidden",
                    "cursor": "pointer",
                },
                {"if": {"column_id": "metric_score"}, "width": "5%"},
                {"if": {"column_id": "metric_status"}, "width": "5%"},
                {"if": {"column_id": "metric_comment"}, "width": "15%"},
            ],
            style_table={"overflowX": "auto"},
            # style_data_conditional=[
            #     {
            #         "if": {"column_id": "input_text"},
            #         "whiteSpace": "pre-line",  # Preserve line breaks
            #         "textOverflow": "ellipsis",
            #     },
            #     {
            #         "if": {"column_id": "output_text"},
            #         "whiteSpace": "pre-line",
            #         "textOverflow": "ellipsis",
            #     },
            # ],
            style_header={
                "backgroundColor": "blue",
                "color": "white",
                "fontWeight": "bold",
            },
            dropdown={
                "metric_score": {
                    "options": [{"label": f"{i}", "value": i} for i in range(1, 11)]
                },
                "metric_status": {
                    "options": [
                        {"label": "Pass", "value": "Pass"},
                        {"label": "Fail", "value": "Fail"},
                    ]
                },
            },
            data=[],  # Initially empty
            editable=True,
        ),
        html.Br(),
        html.Button(
            "Update",
            id="update-button",
            n_clicks=0,
            style={
                "backgroundColor": "blue",
                "color": "white",
                "fontSize": "16px",
                "padding": "10px 20px",
            },
        ),
        html.Div(id="update-status"),
    ]
)
