import axios from "axios";
import { useEffect } from "react";
import { useNavigate, useLocation } from "react-router-dom";

import useRefreshToken from "./useRefreshToken";
import useTokens from "./useTokens";

const useAxiosPrivate = () => {  
    const navigate = useNavigate();
    const location = useLocation();

    const refresh = useRefreshToken();
    const { getAccessToken } = useTokens();

    useEffect(() => {

        if (!getAccessToken()) {
            console.error('No access token found');
            navigate('/login', { state: { from: location } });
            return;
        }

        const requestIntercept = axios.interceptors.request.use(
            config => {
                if (!config.headers['Authorization']) {
                    config.headers['Authorization'] = `Bearer ${getAccessToken()}`;
                }
                return config;
            }, (error) => Promise.reject(error)
        );

        const responseIntercept = axios.interceptors.response.use(
            response => response,
            async (error) => {
                const prevRequest = error?.config;
                if (error?.response?.status === 403 && !prevRequest?.sent) {
                    prevRequest.sent = true;

                    try {
                        const newAccessToken = await refresh();
                        prevRequest.headers['Authorization'] = `Bearer ${newAccessToken}`;
                    
                    } catch (error) {
                        navigate('/login', { state: { from: location } });
                        return Promise.reject(error);
                    }

                    return axios(prevRequest);
                }
                return Promise.reject(error);
            }
        );

        return () => {
            axios.interceptors.request.eject(requestIntercept);
            axios.interceptors.response.eject(responseIntercept);
        }
    }, [getAccessToken, refresh])

    return axios;
}

export default useAxiosPrivate;