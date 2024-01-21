import { PriceResponse } from './types';

export const formatChartData = (data: PriceResponse) => {
    return {
        labels: data.timestamps,
        datasets: data.datasets.map(dataset => ({
            // label: dataset.label,
            label: `${dataset.label[0]} ${dataset.label[1]} ${dataset.label[2]}`,
            data: dataset.data,
            fill: false,
        })),
    };
};

export const formatPriceDetails = (data: PriceResponse) => {
    const details = data.datasets.map(dataset => ({
        region: dataset.label[0],
        instance_type: dataset.label[1],
        product_description: dataset.label[2],
        min: dataset.min,
        max: dataset.max,
        avg: dataset.avg,
        std: dataset.std,
    }))
    return details;
};