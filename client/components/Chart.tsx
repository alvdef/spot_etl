import { useEffect, useState } from 'react';

import useAxiosPrivate from '../hooks/useAuthAxios';

const Chart = () => {
    const axiosPrivate = useAxiosPrivate();
    
    const [chartData, setChartData] = useState();

    useEffect(() => {
        let isMounted = true;
        const controller = new AbortController();

        const fetchData = async () => {
            try {
                // @ts-ignore
                const res = await axiosPrivate.get(`${import.meta.env.VITE_API_URL}/prices/spot`, {
                    params: {
                        region: 'us-east-1',
                    },
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    signal: controller.signal
                });
                const data = res.data;
                console.log(data);
                isMounted && setChartData(data);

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



    return (
        <div>
            <h1>Chart</h1>
        </div>
    )
}

export default Chart;
