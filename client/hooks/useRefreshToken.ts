import axios from 'axios';
import useTokens from './useTokens';

const useRefreshToken = () => {
    const { setTokens, refreshToken } = useTokens();

    
    const refresh = async () => {
        if (!refreshToken) {
            console.error('No refresh token found');
            throw new Error('No refresh token found');
        }
        // @ts-ignore
        const response = await axios.post(`${import.meta.env.VITE_API_URL}/auth/refresh`, {
            params: {
                refreshToken,
            }
        });
        setTokens(response.data.accessToken, response.data.refreshToken);
        return response.data.accessToken;
    }
    return refresh;
};

export default useRefreshToken;