import { 
    Chart as ChartJS, LineElement,
    PointElement, Legend, CategoryScale, 
    LinearScale, Colors, Title, Tooltip
} from "chart.js";
import { Line } from 'react-chartjs-2';

import { ChartData } from '../utils/types';


ChartJS.register(
    LineElement, 
    Legend, 
    CategoryScale, 
    LinearScale, 
    PointElement, 
    Colors,
    Title,
    Tooltip,
);

const options = {
    responsive: true,
    plugins: {
        legend: {
            position: 'top', // or 'left', 'right', 'bottom', 'center', 'chartArea'
        },
        colors: {
            forceOverride: true,
            // enabled: true,
        },
    },
}

const Chart = ({ chartData }: { chartData: ChartData | null}) => {

    if (!chartData) {
        return <p>Chart data is not available</p>
    
    } else {
        return (
            <div className="chart">
                <Line data={chartData} options={options} />
            </div>
        
        )
    }
}

export default Chart;