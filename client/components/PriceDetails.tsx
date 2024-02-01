import { AgGridReact } from 'ag-grid-react'; // React Grid Logic
import "ag-grid-community/styles/ag-grid.css"; // Core CSS
import "ag-grid-community/styles/ag-theme-quartz.css"; // Theme

import { PriceDetails } from '../utils/types';

const PriceDetails = ({ priceDetails }: { priceDetails: PriceDetails }) => {

  const colDefs = [
    { field: 'region', headerName: 'Region' },
    { field: 'instance_type', headerName: 'Instance Type' },
    { field: 'product_description', headerName: 'Product Description' },
    { field: 'min', headerName: 'Min' },
    { field: 'max', headerName: 'Max' },
    { field: 'avg', headerName: 'Avg' },
    { field: 'std', headerName: 'Std' },
  ];
  console.log(priceDetails);
  return (
    <div className="ag-theme-quartz" style={{ height: 500 }}>
      <AgGridReact rowData={priceDetails} columnDefs={colDefs} />
    </div>
  )

}

export default PriceDetails;