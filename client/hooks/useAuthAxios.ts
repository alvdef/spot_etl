import axios from "axios";
import qs from "qs";
import { useEffect } from "react";
import { useNavigate, useLocation } from "react-router-dom";

import useRefreshToken from "./useRefreshToken";
import useTokens from "./useTokens";

const axiosPrivate = axios.create({
    baseURL: import.meta.env.VITE_API_URL,
    headers: { 'Content-Type': 'application/json' },
    paramsSerializer: params => qs.stringify(params, { arrayFormat: 'repeat' }),
});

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

        const requestIntercept = axiosPrivate.interceptors.request.use(
            config => {
                if (!config.headers['Authorization']) {
                    config.headers['Authorization'] = `Bearer ${getAccessToken()}`;
                }
                return config;
            }, (error) => Promise.reject(error)
        );

        const responseIntercept = axiosPrivate.interceptors.response.use(
            response => response,
            async (error) => {
                const prevRequest = error?.config;
                if (error?.response?.status === 403 && !prevRequest?.sent) {
                    prevRequest.sent = true;
                    const newAccessToken = await refresh();
                    prevRequest.headers['Authorization'] = `Bearer ${newAccessToken}`;
                    return axiosPrivate(prevRequest);
                
                } else if (error?.response?.status === 403 && prevRequest?.sent) {
                    navigate('/login', { state: { from: location } });
                }

                return Promise.reject(error);
            }

        );

        return () => {
            axiosPrivate.interceptors.request.eject(requestIntercept);
            axiosPrivate.interceptors.response.eject(responseIntercept);
        }
    }, [refresh, getAccessToken()])

    return axiosPrivate;
}
export default useAxiosPrivate;