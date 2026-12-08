import json
from datetime import datetime
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel

class Order(BaseModel):
    item :str 
    order_date : datetime

order = Order(item="Laptop", order_date=datetime.now())
# make pydantic model to python dict, json dict, fastapi dict, json text, parsed dict and restored model
python_dict = order.model_dump()
# make json compatible dict using model_dump with mode="json"
json_dict = order.model_dump(mode="json")
# make fastapi compatible dict using jsonable_encoder
fastapi_dict = jsonable_encoder(order)
# make json text using model_dump_json
json_text = order.model_dump_json(indent=4)
# parse json text to dict using json.loads
parsed_dict = json.loads(json_text)
# restore pydantic model from parsed dict using model_validate
restored_model = Order.model_validate(parsed_dict)

print(python_dict["order_date"], type(python_dict["order_date"]))
print(json_dict["order_date"], type(json_dict["order_date"]))
print(fastapi_dict["order_date"], type(fastapi_dict["order_date"]))
print(json_text, type(json_text))
print(parsed_dict, type(parsed_dict))
print(restored_model, type(restored_model))