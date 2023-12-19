import { Route, Routes } from 'react-router-dom';

import Login from '../components/Login';
import Chart from '../components/Chart';

function App() {

  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/" element={<Chart />} />
    </Routes>
  )
}

export default App;