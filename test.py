import asyncio
from packages.data_collection import AWSInfoRetriever


async def main():
    aws_info = AWSInfoRetriever()
    response = await aws_info.infer_instance_types(mem_per_cpu=10, vcpu=4)
    print(response)


asyncio.run(main())


# response = infer_instance_types(mem_per_cpu=10, vcpu=4)
# print(response)
