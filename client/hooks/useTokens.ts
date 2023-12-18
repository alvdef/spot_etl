import { useEffect, useState } from "react";

export const useTokens: UseTokens = () => {
    const [accessToken, setAccessToken] = useState<string | null>(null);
    const [refreshToken, setRefreshToken] = useState<string | null>(null);

    useEffect(() => {
        const accessToken = localStorage.getItem("access_token");
        const refreshToken = localStorage.getItem("refresh_token");
        setAccessToken(accessToken);
        setRefreshToken(refreshToken);
    }, []);

    const saveTokens = (accessToken: string, refreshToken: string) => {
        localStorage.setItem("access_token", accessToken);
        localStorage.setItem("refresh_token", refreshToken);
        setAccessToken(accessToken);
        setRefreshToken(refreshToken);
    };

    return {
        setTokens: saveTokens,
        accessToken,
        refreshToken,
    };
}
type UseTokens = () => {
    setTokens: (accessToken: string, refreshToken: string) => void;
    accessToken: string | null;
    refreshToken: string | null;
};
