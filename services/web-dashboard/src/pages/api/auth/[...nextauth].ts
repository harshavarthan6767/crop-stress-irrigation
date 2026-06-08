import NextAuth from 'next-auth';
import CredentialsProvider from 'next-auth/providers/credentials';
import { farmAPI } from '@/utils/api';

export default NextAuth({
  providers: [
    CredentialsProvider({
      name: 'JWT Token',
      credentials: {
        token: { label: 'JWT Token', type: 'text' },
      },
      async authorize(credentials) {
        if (!credentials?.token) {
          return null;
        }

        try {
          // Verify token with API Gateway
          const response = await farmAPI.login(credentials.token);

          if (response.status === 200) {
            return {
              id: 'user',
              token: credentials.token,
            };
          }

          return null;
        } catch (error) {
          console.error('Authentication error:', error);
          return null;
        }
      },
    }),
  ],
  session: {
    strategy: 'jwt',
  },
  callbacks: {
    async jwt({ token, user }) {
      if (user) {
        token.accessToken = user.token;
        token.userId = user.id;
      }
      return token;
    },
    async session({ session, token }) {
      session.accessToken = token.accessToken as string;
      session.userId = token.userId as string;
      return session;
    },
  },
  pages: {
    signIn: '/login',
  },
});