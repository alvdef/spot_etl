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

    useEffect(() => {
        let isMounted = true;
        const controller = new AbortController();

        const fetchData = async () => {
            try {
                // @ts-ignore
                const res = await axiosPrivate.get(`${import.meta.env.VITE_API_URL}/prices/spot`, {
                    params: { graph: true, regions: ['us-east-1', 'us-east-2'], instance_types: ['m5.xlarge', 'm5.large'] },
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
    }, []);



    if (chartData) {
        console.log(chartData);
        return (
            <div>
                <Line data={chartData} />
            </div>
        )
    }
}

export default Chart;
