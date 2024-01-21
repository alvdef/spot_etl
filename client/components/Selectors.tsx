import { useEffect } from 'react';
import Select from 'react-select';

import useAxiosPrivate from '../hooks/useAuthAxios';
import DatePicker from './DatePicker';
import { SelectorsProps } from '../utils/types';

const Selectors = ({
  allRegions, setAllRegions,
  allInstanceTypes, setAllInstanceTypes,
  allProductDescriptions, setAllProductDescriptions,
  regions, setRegions,
  instanceTypes, setInstanceTypes,
  productDescriptions, setProductDescriptions,
  startDate, setStartDate,
  endDate, setEndDate
}: SelectorsProps) => {
  const axiosPrivate = useAxiosPrivate();

  useEffect(() => {
    let isMounted = true;

    const fetchOverview = async () => {
      if (!isMounted) return;
      try {
        // @ts-ignore
        const res = await axiosPrivate.get(`${import.meta.env.VITE_API_URL}/spot/info`);
        const data = res.data;

        data.regions.sort();
        data.instance_types.sort();
        data.product_descriptions.sort();

        setAllRegions(data.regions),
        setAllInstanceTypes(data.instance_types),
        setAllProductDescriptions(data.product_descriptions),

        setRegions([data.regions[0]]),
        setInstanceTypes([data.instance_types[0]]),
        setProductDescriptions([data.product_descriptions[0]])

      } catch (err) {
        console.error(err);
      }
    }
    fetchOverview();

    return () => { isMounted = false }
  }, []);

  return (
    <div className="selectors">
      <div>
         <p>Regions</p>
        <Selector all={allRegions || []} selected={regions || []} setSelected={setRegions} />
      </div>
      <div>
         <p>Instance Types</p>
        <Selector all={allInstanceTypes || []} selected={instanceTypes || []} setSelected={setInstanceTypes} />
      </div>
      <div>
         <p>Product Descriptions</p>
        <Selector all={allProductDescriptions || []} selected={productDescriptions || []} setSelected={setProductDescriptions} />
      </div>

      <div>
        <p>Start Date</p>
        <DatePicker value={startDate} onChange={setStartDate} />
      </div>

      <div>
        <p>End Date</p>
        <DatePicker value={endDate} onChange={setEndDate} />
      </div>
    </div>
  )
};


const Selector = ({
  all, selected, setSelected
}: {
  all: string[], selected: string[], setSelected: Function
}) => {

  return (
    <Select
      onChange={(e: any) => setSelected(e.map((component: any) => component.value))}
      options={all.map((component) => ({ value: component, label: component }))}
      defaultValue={selected.map((component) => ({ value: component, label: component }))}
      isMulti
    />
  )
};

export default Selectors;