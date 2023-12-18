import { useGoogleLogin } from '@react-oauth/google';

import { getTokensFromServer } from '../lib/api';

function Login() {
  const login = useGoogleLogin({
    onSuccess: getTokensFromServer,
    flow: 'auth-code',
  });

  return (
    <div>
      <button onClick={login}>Login</button>

    </div>
  )
}

export default Login;