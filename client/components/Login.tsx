import { useNavigate } from 'react-router-dom';
import { CodeResponse, useGoogleLogin } from '@react-oauth/google';
import { v4 as uuidv4 } from 'uuid';
import axios from 'axios';

import useTokens from '../hooks/useTokens';

function Login() {
  const navigate = useNavigate();
  
  const state = uuidv4();
  const { setTokens } = useTokens();
  
  const login = useGoogleLogin({
    onSuccess: async (googleUser: CodeResponse) => {
      try {
        const response = await axios.get(`${import.meta.env.VITE_API_URL}/auth/validate`, {
          params: {
            code: googleUser.code,
            scope: googleUser.scope,
            state: googleUser.state,
          }
        });
        console.log('tokens', response.data)
        setTokens(response.data.access_token, response.data.refresh_token);
        navigate('/')
        
      } catch (error) {
        console.error('Error on login', error)
      }
    },
    onError: (error) => {
      console.log('error', error);
    },
    flow: 'auth-code',
    state,
  });

  return (
    <div>
      <button onClick={login}>Login</button>
    </div>
  )
}

export default Login;