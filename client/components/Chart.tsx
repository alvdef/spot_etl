import { useEffect, useState } from 'react';

const Chart = () => {
    const [chartData, setChartData] = useState();

    useEffect(() => {
        let isMounted = true;
        const controller = new AbortController();

        const fetchData = async () => {
            try {
                const res = await fetch('http://localhost:5000/api/chart', {
                    signal: controller.signal
                });
                const data = await res.json();
                isMounted && setChartData(data);

            } catch (err) {
                console.log(err);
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
