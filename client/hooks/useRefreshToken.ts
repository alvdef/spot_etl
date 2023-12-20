import axios from 'axios';
import useTokens from './useTokens';

const useRefreshToken = () => {
    const { setTokens, getRefreshToken } = useTokens();

    
    const refresh = async () => {
        const refreshToken = getRefreshToken();
        if (!refreshToken) {
            console.error('No refresh token found');
            throw new Error('No refresh token found');
        }
        // @ts-ignore
        const response = await axios.post(`${import.meta.env.VITE_API_URL}/auth/refresh`, {
            grant_type: 'refresh_token',
            refresh_token: refreshToken
        });
        setTokens(response.data.access_token, response.data.refresh_token);
        return response.data.access_token;
    }
    return refresh;
};

export default useRefreshToken;