import { Package } from '../types';
import authService from './auth';
import { API_ENDPOINTS } from './api/endpoints';

class PackagesService {
  private static instance: PackagesService;

  private constructor() {}

  public static getInstance(): PackagesService {
    if (!PackagesService.instance) {
      PackagesService.instance = new PackagesService();
    }
    return PackagesService.instance;
  }

  async getPackages(): Promise<Package[]> {
    try {
      const response = await fetch(API_ENDPOINTS.packages.list, {
        headers: {
          'Content-Type': 'application/json',
        },
      });

      if (!response.ok) {
        throw new Error('Failed to fetch packages');
      }

      return response.json();
    } catch (error) {
      console.error('Error fetching packages:', error);
      throw error;
    }
  }
}

export default PackagesService.getInstance();
