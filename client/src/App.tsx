import { useEffect, useState } from 'react';

import { ChartData, PriceResponse } from '../utils/types';
import { formatChartData, formatPriceDetails } from '../utils/utils';

import Login from '../components/Login';
import Chart from '../components/Chart';
import Selectors from '../components/Selectors';
import PriceDetails from '../components/PriceDetails';
import { DateOption, defaultOptions as dateOptions } from '../components/DatePicker';
import useAxiosPrivate from '../hooks/useAuthAxios';


function App() {
  const axiosPrivate = useAxiosPrivate();

  const [chartData, setChartData] = useState<ChartData | null>(null);
  const [priceDetails, setPriceDetails] = useState<any>(null);

  const [allRegions, setAllRegions] = useState<Array<string> | null>(null);
  const [allInstanceTypes, setAllInstanceTypes] = useState<Array<string> | null>(null);
  const [allProductDescriptions, setAllProductDescriptions] = useState<Array<string> | null>(null);

  const [regions, setRegions] = useState<Array<string> | null>(null);
  const [instanceTypes, setInstanceTypes] = useState<Array<string> | null>(null);
  const [productDescriptions, setProductDescriptions] = useState<Array<string> | null>(null);
  const [startDate, setStartDate] = useState<DateOption | null>(dateOptions[0] as DateOption); // today
  const [endDate, setEndDate] = useState<DateOption | null>(dateOptions[2] as DateOption); // yesterday

  useEffect(() => {
    const fetchPrices = async () => {
      if (!regions || !instanceTypes || !productDescriptions || !startDate || !endDate) return;
      try {
        // @ts-ignore
        const res = await axiosPrivate.get(`${import.meta.env.VITE_API_URL}/spot/prices`, {
          params: {
            graph: true, regions: regions, instance_types: instanceTypes,
            product_descriptions: productDescriptions,
            // retrieval_start: startDate.date.toISOString(), retrieval_end: endDate.date.toISOString() 
          },
        });
        const data: PriceResponse = res.data;
        console.log(data);
        setPriceDetails(formatPriceDetails(data));
        setChartData(formatChartData(data));

      } catch (err) {
        console.error(err);
      }
    }
    fetchPrices();

  }, [regions, instanceTypes, productDescriptions, startDate, endDate]);


  return (
    <div className="App">
      <Login />
      <Selectors 
        allRegions={allRegions} setAllRegions={setAllRegions}
        allInstanceTypes={allInstanceTypes} setAllInstanceTypes={setAllInstanceTypes}
        allProductDescriptions={allProductDescriptions} setAllProductDescriptions={setAllProductDescriptions}
        regions={regions} setRegions={setRegions}
        instanceTypes={instanceTypes} setInstanceTypes={setInstanceTypes}
        productDescriptions={productDescriptions} setProductDescriptions={setProductDescriptions}
        startDate={startDate} setStartDate={setStartDate}
        endDate={endDate} setEndDate={setEndDate}
      />

      <Chart chartData={chartData} />

      <PriceDetails data={priceDetails} />

    </div>
  )
}

export default App;