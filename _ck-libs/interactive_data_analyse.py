
import numpy as np
from datetime import datetime, timedelta
import dash
from dash import dcc, html
from dash.dependencies import Input, Output
import plotly.graph_objs as go
import numpy as np

# Sample data
data = """
20240701150014        13/13
20240628150006        4/13
20240626150006        11/12
20240625150004        12/12
20240624150005        9/12
20240623150007        10/12
20240622150007        10/12
20240621150007        10/12
20240620150006        12/12
20240618150008        10/12
20240617150005        10/12
20240617030707        12/12
20240614150004        12/12
20240613150005        10/12
20240613015849        11/12
20240612150007        10/11
20240611150055        11/11
20240610150005        9/11
20240609150005        9/11
20240608150007        9/11
20240606150006        11/11
20240605150006        11/11
20240604220456        8/11
20240603150006        11/11
20240602150007        9/11
20240531150005        11/11
20240530150004        11/11
20240529150004        11/11
20240529082833        11/11
20240528150005        11/11
20240527150004        10/11
20240526150005        10/11
20240525150003        10/11
20240524150004        10/11
20240523150003        11/11
20240522150004        11/11
20240521150004        10/11
20240520150003        9/11
20240519150005        11/11
20240518150006        11/11
20240517150003        5/11
20240516150003        10/11
20240516000558        11/11
20240515150059        9/11
20240515031506        8/11
20240514150004        8/11
20240513150004        8/11
20240509150003        8/11
20240508222242        8/14
20240507150007        10/14
20240506150003        11/13
20240505150004        10/13
20240504150004        10/13
20240503150004        10/13
20240502150004        10/12
20240501150003        10/12
20240430150006        10/12
20240429150003        10/12
20240428230118        7/11
20240426150004        8/11
20240425150004        8/11
20240424150004        8/11
20240423150003        7/11
20240422150008        5/11
20240422054037        8/11
20240414150003        10/11
20240413150005        9/11
20240412150005        8/11
20240411150003        9/11
20240410150007        10/11
20240410043711        10/11
20240409150005        9/11
20240408150004        10/11
20240407200003        9/11
20240406200005        9/11
20240403222502        8/11
20240403190005        10/11
20240402160005        10/11
"""

# 1. Initialize an empty list to store (date, pass_tcs) tuples.
date_pass_tcs_list = []

# 2. For each line in the data:
for line in data.strip().split('\n'):
    # a. Split the line by tabs and slashes to extract date, passed tests, and total tests.
    parts = line.split()
    date_str, ratio_str = parts[0], parts[1]
    passed, total = map(int, ratio_str.split('/'))
    date = datetime.strptime(date_str, "%Y%m%d%H%M%S")
    
    # b. Calculate pass_tcs = passed tests / total tests.
    pass_tcs = passed
    
    # c. Append (date, pass_tcs) to the list.
    date_pass_tcs_list.append((date, pass_tcs))


date_pass_tcs_list.sort(key=lambda x: x[0])

pass_tcss = [ratio for _, ratio in date_pass_tcs_list]
dates = [date for date, _ in date_pass_tcs_list]

# Initialize Dash app
app = dash.Dash(__name__)

# Global variable to track clicked points
clicked_points = {}

# App layout
app.layout = html.Div([
    dcc.Graph(
        id='pass-ratio-plot',
        figure={
            'data': [
                go.Scatter(
                    x=dates,
                    y=pass_tcss,
                    mode='markers+lines',
                    marker=dict(size=10),
                    text=[f'Date: {date}, Day: {date.strftime("%A")}, Pass No.: {ratio:.2f}' for date, ratio in zip(dates, pass_tcss)]
                )
            ],
            'layout': {
                'title': 'OB Pass Ratio Over Time',
                'xaxis': {'title': 'Date'},
                'yaxis': {'title': 'Pass No.'},
                'clickmode': 'event+select'
            }
        }
    )
])

# Callback to update figure on click
@app.callback(
    Output('pass-ratio-plot', 'figure'),
    [Input('pass-ratio-plot', 'clickData')],
    [dash.dependencies.State('pass-ratio-plot', 'figure')]
)
def display_click_data(clickData, figure):
    if clickData:
        point_index = clickData['points'][0]['pointIndex']
        x = clickData['points'][0]['x']
        y = clickData['points'][0]['y']
        point_id = f"{x}-{y}"  # Unique identifier for each point

        # Check if the point was previously clicked
        if point_id in clicked_points:
            # Remove annotation for this point
            figure['layout']['annotations'] = [ann for ann in figure['layout'].get('annotations', []) if ann['text'] != clicked_points[point_id]]
            del clicked_points[point_id]  # Remove point from tracking
        else:
            # Add new annotation for this point
            annotation = dict(
                x=x,
                y=y,
                xref='x',
                yref='y',
                text=f"Date: {x}, Pass No.: {y:.2f}",
                showarrow=True,
                arrowhead=7,
                ax=0,
                ay=-40
            )
            if 'annotations' not in figure['layout']:
                figure['layout']['annotations'] = []
            figure['layout']['annotations'].append(annotation)
            clicked_points[point_id] = f'Date: {x}, Pass No.: {y:.2f}'  # Track clicked point

    return figure

if __name__ == '__main__':
    app.run_server(debug=True)