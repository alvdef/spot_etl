import asyncio
from packages.data_collection.aws_data import infer_instance_types


async def main():
    response = await infer_instance_types(mem_per_cpu=10, vcpu=4)
    print(response)


asyncio.run(main())


# response = infer_instance_types(mem_per_cpu=10, vcpu=4)
# print(response)
