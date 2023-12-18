// import { CredentialResponse } from '@react-oauth/google';
import axios from 'axios';

// @ts-ignore
const api = axios.create({
    baseURL: import.meta.env.VITE_API_URL as string,
});

// authuser, code, prompt, scope
export const getTokensFromServer = async (authCode: any) => {
    // @ts-ignore
    const response = await axios.get(`${import.meta.env.VITE_API_URL}/auth/validate`, { authCode });
    console.log(response);
}

