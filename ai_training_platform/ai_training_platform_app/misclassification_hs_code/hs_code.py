import json

declaration_data=json.loads("""
    {
  "data": {
    "declaration_versioned_list": [
      {
        "id": "904",
        "versioned_data": {
          "items_data": [
            {
              "id": "1439",
              "color": null,
              "drive": null,
              "hsCode": "1029019000",
              "weight": "201.0",
              "invoice": "1242",
              "condition": "New",
              "engine_no": null,
              "model_name": null,
              "year_build": null,
              "goods_value": "200.0",
              "vehicle_type": null,
              "exchange_rate": 1,
              "vehicle_brand": null,
              "exemption_type": "Industrial Exemption",
              "engine_capacity": null,
              "hs_code_duty_fee": "5.0",
              "carriage_capacity": null,
              "country_of_origin": "AFGHANISTAN",
              "goods_description": "Other live oryx",
              "local_goods_value": 200,
              "specification_std": null,
              "manufacturing_date": null,
              "passenger_capacity": null,
              "weight_measurement": "Kilograms",
              "static_quantity_unit": 100,
              "vehicle_chassis_nmbr": null,
              "exemption_reference_no": ""
            }
          ],
          "invoice_datas": [
            {
              "id": "1242",
              "value": "200.0",
              "seller": "Rajmohan Roy",
              "currency": "UAE DIRHAM",
              "cif_value": "None",
              "invoice_no": "ABC-422",
              "no_of_pages": null,
              "freight_cost": "201.0",
              "invoice_date": "2025-12-18",
              "invoice_type": "Invoice",
              "payment_term": "Cash - Cash Payment",
              "declaration_id": "7aaeaea6-ff42-43dd-977a-d781564110f4",
              "insurance_cost": "200.0",
              "no_of_lines_item": null,
              "terms_of_delivery": "DDP",
              "freight_cost_measurements": "Per Kilogram",
              "insurance_cost_measurements": "Per Kilogram"
            }
          ],
          "payment_datas": [
            {
              "id": "845",
              "deposit": "1000.00",
              "payment_date": "11th Dec, 2025, 10:45 AM",
              "payment_mode": "Online",
              "knowledge_fee": "25.00",
              "extrensic_hash": "0x2c25279c45b82f477a4cda56558d459599ae0a796c10e1298d49f09e75077fa3",
              "custom_duty_fee": "10.00",
              "total_payable_amount": "1035.00",
              "declaration_fine_type": "",
              "declaration_fine_amount": ""
            }
          ],
          "shipping_datas": {
            "id": "904",
            "hawb": "asdas",
            "mawb_bol": "ADDa",
            "cargo_type": "General",
            "net_weight": "200.0",
            "gross_weight": "201.0",
            "package_info": [
              {
                "package_type": "CONTAINER",
                "shipping_marks": "201",
                "number_of_packages": 201
              }
            ],
            "port_of_load": "Aappilattoq - Upernavik Heliport",
            "shedule_date": "2025-08-01",
            "container_info": [],
            "declaration_id": "7aaeaea6-ff42-43dd-977a-d781564110f4",
            "flight_carreir": "FL1234",
            "port_of_discharge": "Apolo",
            "original_load_port": "Aappilattoq - Nanortalik Heliport",
            "carreir_registration_no": "",
            "net_weight_meassument_key": "Kilograms",
            "gross_weight_meassument_key": "Kilograms"
          },
          "declaration_data": {
            "id": "7aaeaea6-ff42-43dd-977a-d781564110f4",
            "invoice": "",
            "vat_trn": "",
            "bol_docs": [],
            "in_audit": "",
            "agent_code": "Global Freight Solutions LLC",
            "created_at": "11th Dec, 2025, 10:45 AM",
            "trade_type": "E-Commerce",
            "iam_user_id": "b2a9c78c-eb9f-4492-9a56-35facdee2b07",
            "is_verified": "on-hold",
            "regime_type": "Import",
            "audit_status": "pending",
            "invoice_docs": [],
            "invoice_file": "",
            "is_completed": "true",
            "packing_docs": [],
            "packing_list": "",
            "purpose_text": "",
            "audit_comment": "",
            "cargo_channel": "Air",
            "export_entity": "",
            "exporter_code": "IECCN7680",
            "import_entity": "Emirates Global Logistics",
            "importer_code": "IECCN7680",
            "bill_of_lading": "",
            "declaration_no": "20251211104045",
            "invoice_choice": "Not Available",
            "purpose_choice": "",
            "declaration_type": "Import to CW from ROW",
            "client_dec_ref_no": "test",
            "notify_party_code": "PortWave Freight Systems",
            "packing_list_file": "",
            "cargo_handler_code": "Adverse Logistics And Trading",
            "bill_of_lading_file": "",
            "country_origin_docs": [],
            "packing_list_choice": "Not Required",
            "bill_of_lading_choice": "Not Required",
            "certificate_country_of_origin": "",
            "certificate_country_of_origin_file": "",
            "certificate_country_of_origin_choice": "Not Available",
            "cert_of_origin_choice_required_reason": null
          }
        },
        "declaration": {
          "id": "7aaeaea6-ff42-43dd-977a-d781564110f4"
        }
      }
    ]
  }
}
""")


def parsed_declaration_data(declaration_data):
  hs_code=declaration_data["data"]["declaration_versioned_list"][0]["versioned_data"]['items_data'][0]['hsCode']
  hs_code_duty_fee=declaration_data["data"]["declaration_versioned_list"][0]["versioned_data"]['items_data'][0]['hs_code_duty_fee']
  hs_code_goods=declaration_data["data"]["declaration_versioned_list"][0]["versioned_data"]['items_data'][0]['goods_description']

  original={"hs_code":hs_code, "hs_code_duty_fee":hs_code_duty_fee, "hs_code_goods":hs_code_goods}
  return original

data=parsed_declaration_data(declaration_data)
print(data)
