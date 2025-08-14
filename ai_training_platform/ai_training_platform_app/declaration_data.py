import json
import requests
import logging
import time 
# Initialize logger
logging.basicConfig(level=logging.ERROR)

# GraphQL URL and headers
GRAPHQL_URL = "https://octa.finloge.com/graphql/"
HEADERS = {
    "Content-Type": "application/json",
    "Authorization": "Bearer 2104abc2000abc"
}

def declaration_graphql_query(declaration_id):
    try:
        # Existing code to fetch declaration data
        GRAPHQL_URL_DECLARATION = "https://declaration-dev.finloge.com/graphql/"
        HEADERS_DECLARATION = {
            "Content-Type": "application/json",
            "Cookie": "csrftoken=ImzuWzoXtrVVPzZQoComVeDEBTkLpwjM",
        }

        query = f"""
            query {{
              retrieve_declaration(id: "{declaration_id}") {{
                registration_data {{
                  id
                  created_at
                  declaration_no
                  regime_type
                  declaration_type
                  purpose_text
                  purpose_choice
                  cargo_channel
                  client_dec_ref_no
                  exporter_code
                  importer_code
                  notify_party_code
                  cargo_handler_code
                  import_entity
                  export_entity
                  trade_type
                  is_verified
                  assign_user_id
                  agent_code
                  assign_user_name
                  detail
                  invoice_choice
                  packing_list_choice
                  bill_of_lading_choice
                  certificate_country_of_origin_choice
                  vat_trn

                  payment {{
                    custom_duty_fee
                    knowledge_fee
                    deposit
                    payment_mode
                    total_payable_amount
                  }}

                  invoice {{
                    id
                    invoice_no
                    invoice_date
                    no_of_pages
                    freight_cost
                    insurance_cost
                    value
                    cif_value
                    no_of_lines_item
                    attested_with_mofaic
                    eaas_attestation_no

                    seller
                    invoice_type
                    terms_of_delivery
                    freight_cost_measurements
                    insurance_cost_measurements
                    currency
                    payment_term
                    items {{
                       id
                       goods_description
                       static_quantity_unit
                       weight
                       goods_value
                       condition
                       hs_codee
                       weight_measurement
                       country_of_origin
                       hs_code_duty_fee
                       hs_code_description
                       exchange_rate
                       local_goods_value
                    }}
                  }}

                  shipping_detail {{
                    shedule_date
                    net_weight
                    gross_weight
                    carreir_registration_no
                    original_load_port
                    port_of_load
                    port_of_discharge
                    net_weight_meassument_key
                    gross_weight_meassument_key
                    cargo_type
                  }}
                }}
                opinions {{
                  id
                  department_id
                  created_at
                  assignee_id
                  assignee_name
                }}
              }}
            }}
        """

        response = requests.post(
            GRAPHQL_URL_DECLARATION,
            json={"query": query, "variables": {}},
            headers=HEADERS_DECLARATION,
            timeout=10
        )

        response.raise_for_status()

        return response.json()['data']

    except requests.RequestException as e:
        logging.error(f"Request failed: {e}")
        return {'error': f"Request failed: {str(e)}"}
    except Exception as e:
        logging.error(f"An error occurred: {e}")
        return {'error': f"An error occurred: {str(e)}"}

def post_data_to_graphql(graphql_data):
    query = """
        mutation PostData($queryText: String!, $ragId: String!) {
          postData(queryText: $queryText, ragId: $ragId) {
            userId
            sessionId
            modelType
            response
            id
          }
        }
    """

    variables = {
        "queryText": json.dumps(graphql_data),
        "ragId": "RiskEngine"
    }

    try:
        response = requests.post(
            GRAPHQL_URL,
            json={"query": query, "variables": variables},
            headers=HEADERS,
            timeout=30
        )

        response.raise_for_status()

        return response.json()

    except requests.RequestException as e:
        for i in range(2):
            try:
                response = requests.post(
                    GRAPHQL_URL,
                    json={"query": query, "variables": variables},
                    headers=HEADERS,
                    timeout=30
                )
                response.raise_for_status()
                return response.json()
            except Exception as e:
                if i < 2:
                    time.sleep(1)
                else:
                    raise

# Fetch GraphQL data
declaration_id = "f487dd59-a6b7-4415-855e-478e6e0240a1"  
graphql_data = declaration_graphql_query(declaration_id)

if 'error' in graphql_data:
    print(graphql_data['error'])
else:
    # Post data to GraphQL
    response = post_data_to_graphql(graphql_data)
    print(response)
