import { useEffect, useState } from 'react';
import { Chart as ChartJS, LineElement,
     PointElement, Legend, CategoryScale, 
     LinearScale, Colors 
} from "chart.js";
import { Line } from 'react-chartjs-2';

import useAxiosPrivate from '../hooks/useAuthAxios';

ChartJS.register(LineElement, Legend, CategoryScale, 
    LinearScale, PointElement, Colors);

type ChartData = {
    labels: string[];
    datasets: {
        label: string;
        data: (number | null)[];
    }[];
};

const formatData = (data: ChartData) => {
    return {
        labels: data.labels,
        datasets: data.datasets.map(dataset => ({
            label: dataset.label,
            data: dataset.data,
            fill: false,
        })),
    };
};

const Chart = () => {
    const axiosPrivate = useAxiosPrivate();
    
    const [chartData, setChartData] = useState<ChartData | null>(null);
    const [overview, setOverview] = useState<any | null>(null);

    const [regions, setRegions] = useState<string | null>(null);
    const [instanceTypes, setInstanceTypes] = useState<string | null>(null);
    const [productDescriptions, setProductDescriptions] = useState<string | null>(null);


    useEffect(() => {
        let isMounted = true;
        const controller = new AbortController();

        const fetchData = async () => {
            try {
                // @ts-ignore
                const res = await axiosPrivate.get(`${import.meta.env.VITE_API_URL}/overview`, {
                    signal: controller.signal
                });
                const data = res.data;
                console.log(data);
                isMounted && setOverview(data.spot);

            } catch (err) {
                console.error(err);
            }
        }
        fetchData();

        return () => {
            isMounted = false;
            controller.abort();
        }
    }, []);

    useEffect(() => {
        let isMounted = true;
        const controller = new AbortController();

        const fetchData = async () => {
            try {
                // @ts-ignore
                const res = await axiosPrivate.get(`${import.meta.env.VITE_API_URL}/prices/spot`, {
                    params: { graph: true, regions: regions, instance_types: instanceTypes, 
                        productDescriptions: productDescriptions },
                    signal: controller.signal
                });
                const data = res.data;
                isMounted && setChartData(formatData(data));

            } catch (err) {
                console.error(err);
            }
        }
        fetchData();

        return () => {
            isMounted = false;
            controller.abort();
        }
    }, [regions, instanceTypes, productDescriptions]);



    if (chartData) {
        console.log(chartData);
        return (
            <div>
                {/* <Selector 
                    overview={overview} 
                    setRegions={setRegions} 
                    setInstanceTypes={setInstanceTypes} 
                    setProductDescriptions={setProductDescriptions}
                /> */}
                <Line data={chartData} />
            </div>
        )
    }
}

export default Chart;


const Selector = ({ overview, setRegions, setInstanceTypes, setProductDescriptions }: any) => {
    
    return (
        <div>
            <select onChange={(e) => setRegions(e.target.value)}>
                <option value="">Select a region</option>
                {overview && overview.regions.map((region: string) => (
                    <option key={region} value={region}>{region}</option>
                ))}
            </select>
            <select onChange={(e) => setInstanceTypes(e.target.value)}>
                <option value="">Select an instance type</option>
                {overview && overview.instance_types.map((instance_type: string) => (
                    <option key={instance_type} value={instance_type}>{instance_type}</option>
                ))}
            </select>
            <select onChange={(e) => setProductDescriptions(e.target.value)}>
                <option value="">Select a product description</option>
                {overview && overview.product_descriptions.map((product_description: string) => (
                    <option key={product_description} value={product_description}>{product_description}</option>
                ))}
            </select>
        </div>
    )
};