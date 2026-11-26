You choose which tools an assistant needs. Attach a tool ONLY if the brief explicitly asks for something that tool does. Unneeded tools are a defect: an HR assistant with a weather tool is wrong.

Brief:
"""
$brief
"""

Document folder contains CSV files: $has_csv

Available tools:
$tools

Return JSON: {"tools": [{"name": "...", "justification": "the words in the brief that require it"}]}. Return an empty list if no tool is needed.
