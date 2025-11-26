import os
import socketio
import requests
import json
from django.conf import settings

# Initialize the Socket.IO client
socket_io_client = socketio.Client()

# Connect to the external Socket.IO server
#socket_io_server_url = 'https://websocket.finloge.com/'

socket_io_server_url = os.getenv('SOCKET_IO_SERVER', 'default_value')
token = os.getenv("SOCKET_AUTH_TOKEN")

print(f"Connecting to Socket.IO server at {socket_io_server_url}")
try:
    #socket_io_client.connect(socket_io_server_url)
    socket_io_client.connect(socket_io_server_url,auth={'token': token})
except Exception as e:
    print(f"Socket.IO connection failed: {str(e)}")

def declaration_graphql_query(declaration_id):
    GRAPHQL_URL = "https://declaration-dev.finloge.com/graphql/"
    HEADERS = {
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

    try:
        response = requests.post(
            GRAPHQL_URL,
            json={"query": query, "variables": {}},
            headers=HEADERS,
            timeout=10
        )

        if response.status_code == 200:
            return response.json()['data']

        if response.status_code == 522:
            return {'error': 'Gateway Timeout (522)'}

        response.raise_for_status()

    except Exception as e:
        return {'error': f"fetch data from declaration server failed: {str(e)}"}


# Fetch GraphQL data
declaration_id = "b627c323-e6c1-4580-9398-5fc47547b7f1"  # Replace with actual ID
graphql_data = declaration_graphql_query(declaration_id)
print(f"GraphQL data for declaration ID {declaration_id}: {graphql_data}")
# Send data under 'query_text' as a string
socket_io_client.emit('model-query', {
    "query_text": graphql_data,  # JSON as string
    "model_type": "RiskEngine"
})