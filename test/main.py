import cProfile
import pstats
import datetime

import data_collection_os as dc_os
import data_collection_it as dc_it
import data_collection_az as dc_az


def si_az(region):
    ec2_reg = dc_az.EC2RegionClient(region)
    prices = ec2_reg.spot_prices()
    with open('prices_az.txt', 'w') as f:
        f.write(str(prices))

def si_it(region):
    ec2_reg = dc_it.EC2RegionClient(region)
    prices = ec2_reg.spot_prices()
    with open('prices_it.txt', 'w') as f:
        f.write(str(prices))

def si_os(region):
    ec2_reg = dc_os.EC2RegionClient(region)
    prices = ec2_reg.spot_prices()
    with open('prices_os.txt', 'w') as f:
        f.write(str(prices))



if __name__ == "__main__":
    
    with open('time.log', 'a') as f:
        print(f"Started si_os call for region us-east-1 at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        f.write(f"Started si_os call for region us-east-1 at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    cProfile.run('si_os("us-east-1")', 'stats_os.dat')
    with open('time_os.txt', 'w') as f:
        p = pstats.Stats('stats_os.dat', stream=f)
        p.sort_stats('time').print_stats()
        
    with open("calls_os.txt", 'w') as f:
        p = pstats.Stats('stats_os.dat', stream=f)
        p.sort_stats('calls').print_stats()     
    
    with open('time.log', 'a') as f:
        print(f"Finished si_os call for region us-east-1 at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        f.write(f"Finished si_os call for region us-east-1 at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    
    with open('time.log', 'a') as f:
        print(f"Started si_it call for region us-east-1 at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        f.write(f"Started si_it call for region us-east-1 at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    cProfile.run('si_it("us-east-1")', 'stats_it.dat')
    with open('time_it.txt', 'w') as f:
        p = pstats.Stats('stats_it.dat', stream=f)
        p.sort_stats('time').print_stats()
        
    with open("calls_it.txt", 'w') as f:
        p = pstats.Stats('stats_it.dat', stream=f)
        p.sort_stats('calls').print_stats()
    
    with open('time.log', 'a') as f:
        print(f"Finished si_it call for region us-east-1 at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        f.write(f"Finished si_it call for region us-east-1 at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    
    with open('time.log', 'a') as f:
        print(f"Started si_az call for region us-east-1 at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        f.write(f"Started si_az call for region us-east-1 at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    cProfile.run('si_az("us-east-1")', 'stats_az.dat')
    with open('time_az.txt', 'w') as f:
        p = pstats.Stats('stats_az.dat', stream=f)
        p.sort_stats('time').print_stats()
        
    with open("calls_az.txt", 'w') as f:
        p = pstats.Stats('stats_az.dat', stream=f)
        p.sort_stats('calls').print_stats()
        
    with open('time.log', 'a') as f:
        print(f"Finished si_az call for region us-east-1 at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        f.write(f"Finished si_az call for region us-east-1 at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")