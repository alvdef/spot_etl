type UseTokens = () => {
    setTokens: (accessToken: string | null, refreshToken: string | null) => void;
    removeTokens: () => void;
    getAccessToken: () => string | null;
    getRefreshToken: () => string | null;
};

const useTokens: UseTokens = () => {
    const setTokens = (acc: string | null = null, rfrs: string | null = null) => {
        try {
            if (acc) {
                localStorage.setItem("spot_accessToken", acc);
            }
            if (rfrs) {
                localStorage.setItem("spot_refreshToken", rfrs);
            }
        } catch (error) {
            console.error("Failed to set tokens in localStorage:", error);
        }
    };

    const removeTokens = () => {
        try {
            localStorage.removeItem("spot_accessToken");
            localStorage.removeItem("spot_refreshToken");
        } catch (error) {
            console.error("Failed to remove tokens from localStorage:", error);
        }
    };

    const getAccessToken = () => {
        return localStorage.getItem("spot_accessToken") || null;
    };

    const getRefreshToken = () => {
        return localStorage.getItem("spot_refreshToken") || null;
    };

    return {
        setTokens,
        removeTokens,
        getAccessToken,
        getRefreshToken,
    };
};

export default useTokens;