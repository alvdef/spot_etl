import { DateOption } from "../components/DatePicker";

export type PriceResponse = {
    timestamps: string[];
    datasets: {
        label: string[];
        data: (number | null)[];
        min: number;
        max: number;
        avg: number;
        std: number;
    }[];
};

export type ChartData = {
    labels: string[];
    datasets: {
        label: string;
        data: (number | null)[];
        fill: boolean;
    }[];
};

export type PriceData = {
    region: string;
    instance_type: string;
    product_description: string;
    min: number;
    max: number;
    avg: number;
    std: number;
};

export type PriceDetails = PriceData[];


export interface SelectorsProps {
    allRegions: Array<string> | null;
    setAllRegions: React.Dispatch<React.SetStateAction<any>>;
    allInstanceTypes: Array<string> | null;
    setAllInstanceTypes: React.Dispatch<React.SetStateAction<any>>;
    allProductDescriptions: Array<string> | null;
    setAllProductDescriptions: React.Dispatch<React.SetStateAction<any>>;
    regions: Array<string> | null;
    setRegions: React.Dispatch<React.SetStateAction<any>>;
    instanceTypes: Array<string> | null;
    setInstanceTypes: React.Dispatch<React.SetStateAction<any>>;
    productDescriptions: Array<string> | null;
    setProductDescriptions: React.Dispatch<React.SetStateAction<any>>;
    startDate: DateOption | null;
    setStartDate: React.Dispatch<React.SetStateAction<DateOption | null>>;
    endDate: DateOption | null;
    setEndDate: React.Dispatch<React.SetStateAction<DateOption | null>>;
}

export interface ChartProps {
    data: ChartData;
    details: PriceResponse;
    regions: Array<string> | null;
    instanceTypes: Array<string> | null;
    productDescriptions: Array<string> | null;
    startDate: DateOption | null;
    endDate: DateOption | null;
    setStartDate: React.Dispatch<React.SetStateAction<DateOption | null>>;
    setEndDate: React.Dispatch<React.SetStateAction<DateOption | null>>;
    setRegions: React.Dispatch<React.SetStateAction<any>>;
    setInstanceTypes: React.Dispatch<React.SetStateAction<any>>;
    setProductDescriptions: React.Dispatch<React.SetStateAction<any>>;
}