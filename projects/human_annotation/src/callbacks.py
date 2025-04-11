import logging
from datetime import datetime

import pandas as pd
from dash import Input, Output, State, callback_context, dcc
from flask import session
from google.cloud import bigquery
from utils.logging import attach_gcp_logger
from utils.settings import Settings

client = bigquery.Client()
settings = Settings()
_ = attach_gcp_logger(
    version=settings.VERSION,
    epic=settings.EPIC,
    component=settings.COMPONENT,
    subcomponent="human-annotation",
)


def log_dash_action():
    ctx = callback_context
    if not ctx.triggered:
        return  # Ignore if no event

    triggered_id = ctx.triggered[0]["prop_id"].split(".")[0]
    username = session.get("user", {}).get("email", "Unknown User")
    # print(f"User '{username}' interacted with '{triggered_id}'")
    logging.info(f"User '{username}' interacted with '{triggered_id}'")


def register_callbacks(app):
    @app.callback(
        Output("experiment-filter", "options"),
        Output("experiment-prompt-mapping", "data"),
        Output("refresh-status", "children"),
        Input("refresh-metadata", "n_clicks"),
    )
    def refresh_metadata(n_clicks):
        log_dash_action()
        if n_clicks > 0:
            query = f"""
            SELECT DISTINCT experiment_id
            , prompt.id AS prompt_id
            , prompt.version 
            FROM `{settings.GCP_PROJECT_ID}`.{settings.DATASET}.prompt_output
            """
            df_metadata = client.query(query).to_dataframe()
            experiment_options = [
                {"label": exp, "value": exp}
                for exp in df_metadata["experiment_id"].unique()
            ]

            experiment_prompt_mapping = (
                df_metadata.groupby("experiment_id")["prompt_id"]
                .unique()
                .apply(list)
                .to_dict()
            )
            return (
                experiment_options,
                experiment_prompt_mapping,
                "✔ Metadata Refreshed",
            )
        return [], [], ""

    @app.callback(
        Output("prompt-filter", "options"),
        Input("experiment-filter", "value"),
        State("experiment-prompt-mapping", "data"),
        prevent_initial_call=True,
    )
    def update_prompt_ids(experiment_id, experiment_prompt_mapping):
        prompt_options = [
            {"label": prompt, "value": prompt}
            for prompt in experiment_prompt_mapping[experiment_id]
        ]
        return prompt_options

    @app.callback(
        Output("full-table-data", "data", allow_duplicate=True),
        Output("annotation-table", "data", allow_duplicate=True),
        Output("total-rows", "children"),
        Output("total-test-cases", "children"),
        Output("annotated-status", "children", allow_duplicate=True),
        Input("fetch-data", "n_clicks"),
        State("experiment-filter", "value"),
        State("prompt-filter", "value"),
        prevent_initial_call=True,
    )
    def fetch_data(n_clicks, experiment_id, prompt_id):
        log_dash_action()
        username = session["user"]["name"]

        if n_clicks > 0 and experiment_id and prompt_id:
            query = f"""
            SELECT
                p.id                 AS prompt_ouptut_id
            , p.prompt.version     AS prompt_version
            , p.test_case_id
            , p.output.input_text  AS input_text
            , p.output.output_text AS output_text
            , CASE
                    WHEN e.prompt_output_id IS NOT NULL THEN 'yes'
                    ELSE 'no'
                END AS annotation_status
            , m.name AS metric_name
            , m.score AS metric_score
            , m.comment AS metric_comment
            , m.status AS metric_status
            FROM
                `{settings.GCP_PROJECT_ID}.{settings.DATASET}.prompt_output` p
                LEFT JOIN (
                    SELECT
                        experiment_id
                    , prompt_output_id
                    , m
                    FROM
                        `{settings.GCP_PROJECT_ID}.{settings.DATASET}.test_evaluation`
                    , UNNEST (metrics) AS m
                    WHERE m.name = '{username}'
                ) e ON p.id = e.prompt_output_id
            WHERE
                p.experiment_id = '{experiment_id}'
                AND p.prompt.id = '{prompt_id}'
            """
            df = client.query(query).to_dataframe()
            df.reset_index(inplace=True)
            df["index"] += 1

            df["short_input_text"] = df["input_text"].map(lambda x: x[:500] + "...")
            df["short_output_text"] = df["output_text"].map(lambda x: x[:500] + "...")

            total_rows = f"Total Rows: {len(df)}"
            total_test_cases = f"Total Test Cases: {df['test_case_id'].nunique()}"
            annotated_count = (
                f"Annotated: {sum(df['annotation_status'] == 'yes')} / {len(df)}"
            )

            return (
                df.to_dict("records"),
                df.to_dict("records"),
                total_rows,
                total_test_cases,
                annotated_count,
            )
        return [], [], [], "", "", ""

    @app.callback(
        Output("modal", "is_open"),
        Output("modal-content", "children"),
        Input("annotation-table", "active_cell"),
        State("annotation-table", "data"),
        State("modal", "is_open"),
        prevent_initial_call=True,
    )
    def show_modal(active_cell, data, is_open):
        if active_cell:
            column_id, row = active_cell["column_id"], active_cell["row"]
            if column_id in {"short_input_text", "short_output_text"}:
                full_text = (
                    data[row]["input_text"]
                    if column_id == "short_input_text"
                    else data[row]["output_text"]
                )
                return True, dcc.Markdown(full_text)

        return is_open, ""

    @app.callback(
        Output("full-table-data", "data", allow_duplicate=True),
        Output("annotation-table", "data", allow_duplicate=True),
        Output("annotated-status", "children", allow_duplicate=True),
        Output("update-status", "children"),
        Output("update-status", "style"),
        Input("update-button", "n_clicks"),
        State("annotated-filter", "value"),
        State("annotation-table", "data"),
        State("full-table-data", "data"),
        State("experiment-filter", "value"),
        prevent_initial_call=True,
    )
    def update(
        n_clicks,
        annotation_filter,
        annotation_data,
        full_data,
        experiment_id,
    ):
        log_dash_action()
        metric_cols = [
            "metric_score",
            "metric_status",
        ]

        if n_clicks > 0 and annotation_data:
            username = session["user"]["name"]

            full_df = pd.DataFrame(full_data)

            for row in annotation_data:
                if all(value for key, value in row.items() if key in metric_cols):
                    row["annotation_status"] = "yes"
                    row["metric_name"] = username

                    write_to_bigquery(experiment_id, row)

            merge_bigquery_data(experiment_id)

            annotated_df = pd.DataFrame(annotation_data)

            merged_df = full_df.merge(
                annotated_df, on=["prompt_ouptut_id"], how="left", suffixes=("", "_new")
            )

            for col in metric_cols + ["metric_comment", "annotation_status"]:
                merged_df[col] = (
                    merged_df[f"{col}_new"]
                    .fillna(merged_df[col])
                    .infer_objects(copy=False)
                )

            merged_df = merged_df[full_df.columns]

            annotated_count = f"Annotated: {sum(merged_df['annotation_status'] == 'yes')} / {len(merged_df)}"

            return (
                merged_df.to_dict("records"),
                merged_df[merged_df["annotation_status"] == annotation_filter].to_dict(
                    "records"
                ),
                annotated_count,
                "Updated!",
                {"color": "green"},
            )

    @app.callback(
        Output("annotation-table", "data", allow_duplicate=True),
        Input("annotated-filter", "value"),
        State("full-table-data", "data"),
        prevent_initial_call=True,
    )
    def filter_by_annotation_status(selected_status, full_data):
        if not selected_status:
            return full_data
        return [row for row in full_data if row["annotation_status"] == selected_status]

    def write_to_bigquery(experiment_id, row):
        # insert to staging table
        row_to_insert = {
            "id": row.get("index"),
            "experiment_id": experiment_id,
            "prompt_output_id": row.get("prompt_ouptut_id"),
            "name": row.get("metric_name"),
            "score": row.get("metric_score"),
            "comment": row.get("metric_comment"),
            "status": row.get("metric_status"),
            "created_at": datetime.now().isoformat(),
        }

        # Insert the row into BigQuery
        errors = client.insert_rows_json(
            f"{settings.DATASET}.human_annotation", [row_to_insert]
        )

        if errors:
            print("Errors occurred:", errors)
        else:
            print("Insert successful!")

    def merge_bigquery_data(experiment_id):
        merge_statement = f"""
        MERGE INTO `{settings.GCP_PROJECT_ID}.{settings.DATASET}.test_evaluation` T USING (
        WITH
            human_annotation AS (
            SELECT
                prompt_output_id
            , ARRAY_AGG (STRUCT (name AS name, score AS score, comment AS comment, CAST(NULL AS FLOAT64) AS threshold, status AS status)) AS metrics
            FROM
                (
                SELECT
                    *
                , ROW_NUMBER() OVER (
                    PARTITION BY
                        prompt_output_id
                    , name
                    ORDER BY
                        created_at DESC
                    ) AS rn
                FROM
                    `{settings.GCP_PROJECT_ID}.{settings.DATASET}.human_annotation`
                WHERE
                    experiment_id = '{experiment_id}'
                ) h
            WHERE
                rn = 1
            GROUP BY
                prompt_output_id
            )
        SELECT
            GENERATE_UUID ()    AS id
        , h.prompt_output_id
        , o.experiment_id
        , o.experiment
        , o.model
        , o.prompt
        , o.test_case_id
        , o.output
        , o.response_time_ms
        , o.usage_metadata
        , o.retrieved_doc_ids
        , o.retrieved_qa_ids
        , 'human'             AS evaluation_type
        , 'prompt'            AS reference_type
        , h.metrics
        , CURRENT_TIMESTAMP() AS created_at
        , CURRENT_TIMESTAMP() AS updated_at
        FROM
            human_annotation h
            LEFT JOIN `{settings.GCP_PROJECT_ID}.{settings.DATASET}.prompt_output` o ON h.prompt_output_id = o.id
        ) S ON T.experiment_id = S.experiment_id
        AND T.prompt_output_id = S.prompt_output_id -- Matching Condition
        WHEN MATCHED THEN
        UPDATE
        SET
        T.experiment = S.experiment
        , T.model = S.model
        , T.prompt = S.prompt
        , T.test_case_id = S.test_case_id
        , T.output = S.output
        , T.response_time_ms = S.response_time_ms
        , T.usage_metadata = S.usage_metadata
        , T.retrieved_doc_ids = S.retrieved_doc_ids
        , T.retrieved_qa_ids = S.retrieved_qa_ids
        , T.evaluation_type = S.evaluation_type
        , T.reference_type = S.reference_type
        , T.metrics = S.metrics
        , T.updated_at = S.updated_at -- Do NOT update `created_at`
        WHEN NOT MATCHED THEN INSERT ROW;

        """
        _ = client.query(merge_statement).result()

    return app
