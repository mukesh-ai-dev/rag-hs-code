from semantic_risk_engine.semantic_analyzer import SemanticAnalyzer
import json

analyzer = SemanticAnalyzer()

test_inputs = [
    "tobacco",
    "tobaco",
    "cigarette",
    "cigerette",
    "alcohol",
    "alkohol",
    "beer",
    "wine",
    "whisky",
    "gun",
    "guns",
    "handgun",
    "rifle",
    "rifel",
    "ammunition"
]

results = []

for text in test_inputs:
    output = analyzer.analyze_declaration(text)
    results.append({
        "input": text,
        "output": output
    })

print(json.dumps(results, indent=2))
