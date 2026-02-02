# read excel file
import pandas as pd
data=pd.read_csv("/Users/mukesh/Downloads/synk/Ai-training-platform/ai_training_platform/ai_training_platform_app/hs_code_dataset/hs_code_dataset_additional_categories.csv")
data = data.fillna("")
# print(data)
# print(type(data))
# print(data['OldHSCode'])
# print(data.iloc[0])

# convert each row to column:entries pair
def row_to_text(row):
    return f"""
Old HS Code: {row['OldHSCode']}
New HS Code : {row['NewHSCode']}
Chapter: {row['Chapter']}
Heading: {row['Heading']}
Subheading: {row['Sub-heading']}
Local Classification Number: {row['Local classification Number']}
Product Description (English): {row['LongDescEn']}
Product Description (Arabic): {row['LongDescAr']}
Unit: {row['Unit']}
Consignment: {row['Consignment']}
Statistical Quantity Unit: {row['StatisticalQtyUnit']}
Is vehicle: {row['IS_Vehicle']}
CDM_Priority: {row['CDM_Priority']}
Duty Percentage: {row['DutyPercentage']}
Alt Duty Percentage: {row['AltDutyPercentage']}
Service Charge: {row['ServiceCharge']}
Exemption:{row['Exemption']}
Specific Duty:{row['SpecificDuty']}
Specific Duty Quantity:{row['SpecificDutyQty']}
VGN Mat: {row['VGNMat']}
"""


def documents_final(data=data):
    documents=data[0:10].apply(row_to_text,axis=1).tolist()
    # each element in document is a semantic knowledge chunk
    print("Raw Documents returned")
    return documents

print(documents_final()[0])